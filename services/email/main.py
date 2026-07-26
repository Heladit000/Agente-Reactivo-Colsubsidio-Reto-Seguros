import asyncio
import email as email_lib
import imaplib
import os
import re
import time
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

# ---------------------------------------------------------------------------
# Email body cleaner — strips quoted reply chains so the agent only sees
# the user's actual reply, not the full thread history.
# ---------------------------------------------------------------------------

_QUOTE_MARKER_RE = re.compile(r"^\s*(>{1,})\s*", re.MULTILINE)

_QUOTE_HEADER_RES = [
    # Gmail / standard: "El sáb, 25 jul 2026 a las 21:23, X escribió:"
    re.compile(
        r"(?:El\s+\w+,\s+\d{1,2}\s+\w+\s+\d{4}\s+a\s+las?\s+\d{1,2}:\d{2}[^,]*,\s*.+?escribió:).*",
        re.DOTALL | re.IGNORECASE,
    ),
    # "On Sat, Jul 25, 2026 at 9:23 PM ... wrote:"
    re.compile(
        r"^(?:On\s+\w+,\s+\w+\s+\d{1,2},\s+\d{4}\s+at\s+[\d:]+\s*[APM]{2}.*?wrote:).*",
        re.DOTALL | re.IGNORECASE,
    ),
    # "---Original Message---" / "----Original Message----"
    re.compile(
        r"^[-]+\s*Original\s+Message\s*[-]+.*",
        re.DOTALL | re.IGNORECASE,
    ),
    # "De: X" / "From: X" style forward/quote blocks
    re.compile(
        r"^[-]+\s*(?:Forwarded|Mensaje\s+reenviado|De:|From:|Enviado:|Sent:).*",
        re.DOTALL | re.IGNORECASE,
    ),
]

_HTML_TAG_RE = re.compile(r"<[^>]+>")

# Common email signatures to strip
_SIGNATURE_DELIMITERS = [
    r"^\s*--\s*$",        # "-- " standard signature delimiter
    r"^\s*_{5,}\s*$",     # "_____" underline-style delimiter
    r"^\s*\*{3,}\s*$",    # "***" divider
]


def _clean_email_body(raw_body: str) -> tuple[str, dict]:
    """Strip quoted chains and signatures. Returns (cleaned_body, diagnostics)."""
    stats = {"raw_len": len(raw_body), "cleaned_len": 0, "removed_quotes": 0,
             "removed_headers": 0, "removed_signature": False}

    lines = raw_body.split("\n")
    cleaned_lines: list[str] = []
    skip_rest = False
    quote_lines_removed = 0
    header_blocks_removed = 0
    sig_removed = False

    # Detect signatures
    sig_patterns = [re.compile(p, re.MULTILINE) for p in _SIGNATURE_DELIMITERS]

    for line in lines:
        if skip_rest:
            # We're past a quote header — everything else is quoted chain
            quote_lines_removed += 1
            continue

        # Check for quote markers (">" at start of line)
        if _QUOTE_MARKER_RE.match(line):
            quote_lines_removed += 1
            continue

        # Check for known quote header patterns in this line
        combined = "\n".join(cleaned_lines + [line])
        for pattern in _QUOTE_HEADER_RES:
            if pattern.search(line):
                # This line starts a quote block — skip the rest
                header_blocks_removed += 1
                skip_rest = True
                # Remove the quote-header line from output
                break

        if skip_rest:
            quote_lines_removed += 1
            continue

        # Check for signature delimiters
        for sp in sig_patterns:
            if sp.match(line):
                sig_removed = True
                skip_rest = True
                break

        if skip_rest:
            continue

        cleaned_lines.append(line)

    # Second pass: if the whole remaining text is just HTML, strip tags
    cleaned = "\n".join(cleaned_lines).strip()
    if cleaned.startswith("<") and cleaned.endswith(">"):
        cleaned = _HTML_TAG_RE.sub("", cleaned)
        cleaned = cleaned.strip()

    # If cleaned is empty, fall back to the first paragraph of raw body
    if not cleaned:
        # Try to find the first non-quoted, non-empty content
        for line in lines:
            stripped = line.strip()
            if stripped and not _QUOTE_MARKER_RE.match(stripped):
                header_match = any(p.search(stripped) for p in _QUOTE_HEADER_RES)
                if not header_match:
                    cleaned = stripped
                    break

    stats["cleaned_len"] = len(cleaned)
    stats["removed_quotes"] = quote_lines_removed
    stats["removed_headers"] = header_blocks_removed
    stats["removed_signature"] = sig_removed

    return cleaned, stats

try:
    import yagmail  # type: ignore
except Exception:
    yagmail = None

AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8000")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", "15"))
FAKED_MODE = os.getenv("FAKED_MODE", "true").lower() == "true"
PORT = int(os.getenv("PORT", "8002"))
GMAIL_USER = os.getenv("GMAIL_USER", "")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")

inbound_queue: list[dict] = []
seen_uids: set[str] = set()


class SendRequest(BaseModel):
    recipient: str
    message: str
    subject: str | None = None


class SendResponse(BaseModel):
    status: str
    detail: str


class SimulateInboundRequest(BaseModel):
    email: str
    message: str
    sender_name: str | None = None


@asynccontextmanager
async def lifespan(a: FastAPI):
    asyncio.create_task(poll_inbound())
    yield


app = FastAPI(title="Email Service", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


@app.post("/send", response_model=SendResponse)
async def send_message(req: SendRequest):
    print(f"[Email] SEND request → {req.recipient}: {req.message[:60]}...")
    if yagmail is not None and GMAIL_USER and not FAKED_MODE:
        try:
            yag = yagmail.SMTP(GMAIL_USER, GMAIL_APP_PASSWORD)
            subject = req.subject or "Colsubsidio - Asesoría de Seguros"
            yag.send(to=req.recipient, subject=subject, contents=req.message)
            print(f"[Email] ✅ Sent to {req.recipient}")
            return SendResponse(status="sent", detail=f"Email enviado a {req.recipient}")
        except Exception as e:
            print(f"[Email] ❌ Send failed: {e}")
            return SendResponse(status="error", detail=str(e))

    print(f"[Email] 📝 Faked mode — not actually sent")
    return SendResponse(
        status="faked",
        detail=f"[FAKED] Email a {req.recipient}: {req.message[:80]}...",
    )


@app.post("/simulate-inbound")
async def simulate_inbound(req: SimulateInboundRequest):
    cleaned_body, diag = _clean_email_body(req.message)
    raw_len = len(req.message)
    print(f"[Email] Simulate inbound: {raw_len} chars → Cleaned: {diag['cleaned_len']} chars "
          f"(removed {diag['removed_quotes']} quote lines, "
          f"{diag['removed_headers']} header blocks, "
          f"signature_stripped={diag['removed_signature']})")
    if not cleaned_body:
        cleaned_body = req.message

    uid = f"{req.email}-{cleaned_body[:40]}-{time.time()}"
    if uid in seen_uids:
        return {"status": "duplicate"}
    seen_uids.add(uid)
    inbound_queue.append({
        "email": req.email,
        "message": cleaned_body,
        "sender_name": req.sender_name,
    })
    return {"status": "queued"}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "faked_mode": FAKED_MODE,
        "agent_url": AGENT_URL,
        "gmail_configured": bool(GMAIL_USER),
    }


def _fetch_imap_messages() -> list[dict]:
    messages: list[dict] = []
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        return messages

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER, GMAIL_APP_PASSWORD)
        mail.select("inbox")

        _, data = mail.search(None, "(UNSEEN)")
        for num in data[0].split():
            _, msg_data = mail.fetch(num, "(RFC822)")
            raw = msg_data[0][1]
            if isinstance(raw, bytes):
                msg = email_lib.message_from_bytes(raw)
            else:
                msg = email_lib.message_from_string(raw)

            sender = msg["From"] or ""
            addr_match = re.search(r"<(.+?)>", sender)
            from_addr = addr_match.group(1) if addr_match else sender.strip()

            sender_name = None
            name_match = re.match(r"^([^<]+)", sender)
            if name_match and addr_match:
                sender_name = name_match.group(1).strip().strip('"')
            elif not addr_match:
                sender_name = sender.split("@")[0] if "@" in sender else sender

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    if ctype == "text/plain":
                        payload = part.get_payload(decode=True)
                        if isinstance(payload, bytes):
                            body = payload.decode(errors="replace")
                        break
            else:
                payload = msg.get_payload(decode=True)
                if isinstance(payload, bytes):
                    body = payload.decode(errors="replace")
                else:
                    body = str(payload)

            body = body.strip()
            if body:
                raw_len = len(body)
                cleaned_body, diag = _clean_email_body(body)
                print(f"[Email] Raw body: {raw_len} chars → Cleaned: {diag['cleaned_len']} chars "
                      f"(removed {diag['removed_quotes']} quote lines, "
                      f"{diag['removed_headers']} header blocks, "
                      f"signature_stripped={diag['removed_signature']})")
                if not cleaned_body:
                    print(f"[Email] WARNING: body was entirely quoted/signature after cleaning, using raw")
                    cleaned_body = body
                uid = f"{from_addr}-{cleaned_body[:50]}"
                if uid not in seen_uids:
                    seen_uids.add(uid)
                    messages.append({
                        "email": from_addr,
                        "message": cleaned_body,
                        "sender_name": sender_name,
                    })

            mail.store(num, "+FLAGS", "\\Seen")

        mail.close()
        mail.logout()
    except Exception:
        pass

    return messages


async def poll_inbound():
    while True:
        while inbound_queue:
            msg = inbound_queue.pop(0)
            await _forward_to_agent(msg["email"], msg["message"], "email", msg.get("sender_name"))

        if not FAKED_MODE and GMAIL_USER:
            real_msgs = await asyncio.to_thread(_fetch_imap_messages)
            for msg in real_msgs:
                await _forward_to_agent(msg["email"], msg["message"], "email", msg.get("sender_name"))

        await asyncio.sleep(POLL_INTERVAL)


async def _forward_to_agent(
    identifier: str, message: str, channel: str, sender_name: str | None = None
) -> None:
    user_id = identifier
    try:
        payload = {"email": identifier, "channel": channel}
        if sender_name:
            payload["name"] = sender_name
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{AGENT_URL}/api/users", json=payload,
            )
            user_data = r.json()
            user_id = user_data.get("user_id", identifier)
    except Exception:
        pass

    last_error = None
    for attempt in range(1, 4):
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                r = await client.post(
                    f"{AGENT_URL}/api/chat/{user_id}",
                    json={"message": message, "channel": channel},
                )
                if r.status_code >= 500:
                    raise Exception(f"Agent returned {r.status_code}")
                resp_data = r.json()
                response_text = resp_data.get("response", "")
                if response_text and yagmail is not None and GMAIL_USER and not FAKED_MODE:
                    yag = yagmail.SMTP(GMAIL_USER, GMAIL_APP_PASSWORD)
                    subject = "Re: Colsubsidio - Asesoría de Seguros"
                    yag.send(to=identifier, subject=subject, contents=response_text)
                elif response_text:
                    print(f"[Email] Response (not sent): {response_text[:100]}...")
                return
        except Exception as e:
            last_error = e
            if attempt < 3:
                delay = 2 * attempt
                print(f"[Email] Retry {attempt}/3 in {delay}s...")
                await asyncio.sleep(delay)

    print(f"[Email] Failed after retries: {last_error}")
    inbound_queue.insert(0, {"email": identifier, "message": message})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
