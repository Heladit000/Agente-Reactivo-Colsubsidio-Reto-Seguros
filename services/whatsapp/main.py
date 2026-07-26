import asyncio
import os
import time
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import Response
from pydantic import BaseModel

load_dotenv()

AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8000")
POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", "15"))
FAKED_MODE = os.getenv("FAKED_MODE", "true").lower() == "true"
PORT = int(os.getenv("PORT", "8001"))
SESSION_DIR = os.getenv("WHATSAPP_SESSION_DIR", "./whatsapp_session")
HEADLESS = os.getenv("WHATSAPP_HEADLESS", "false").lower() == "true"

inbound_queue: list[dict] = []
seen_messages: set[str] = set()


class SendRequest(BaseModel):
    recipient: str
    message: str


class SendResponse(BaseModel):
    status: str
    detail: str


class SimulateInboundRequest(BaseModel):
    phone: str
    message: str


class WhatsAppClient:
    def __init__(self) -> None:
        self._page = None
        self._browser = None
        self._playwright = None
        self._processed_ids: set[str] = set()
        self._ready = False

    async def start(self) -> None:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return

        os.makedirs(SESSION_DIR, exist_ok=True)
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=SESSION_DIR,
            headless=HEADLESS,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self._page = await self._browser.new_page()
        await self._page.goto("https://web.whatsapp.com", wait_until="domcontentloaded")
        try:
            await self._page.wait_for_selector(
                'div[contenteditable="true"]', timeout=120000
            )
            self._ready = True
        except Exception:
            print("[WhatsApp] QR code not scanned yet")
            print("[WhatsApp] → GET http://localhost:8001/qr-code to see the QR image")
            print("[WhatsApp] → or open whatsapp_qr.png in this directory")
            if self._page:
                try:
                    self._page.screenshot(path="whatsapp_qr.png")
                except Exception:
                    pass
            self._ready = False

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def send_message(self, phone: str, message: str) -> str:
        if not self._ready or not self._page:
            return "client not ready"
        encoded = message.replace("\n", "%0A").replace(" ", "%20")
        url = f"https://web.whatsapp.com/send?phone={phone}&text={encoded}"
        await self._page.goto(url, wait_until="domcontentloaded")
        try:
            await self._page.wait_for_selector(
                'div[contenteditable="true"]', timeout=30000
            )
            await asyncio.sleep(1)
            await self._page.press('div[contenteditable="true"]', "Enter")
            await asyncio.sleep(1)
            return "sent"
        except Exception:
            return "send_failed"

    async def poll_messages(self) -> list[dict]:
        if not self._ready or not self._page:
            return []
        messages: list[dict] = []

        try:
            chat_selectors = [
                'div[aria-label="Chat list"] > div',
                'div[data-testid="chat-list"] > div',
                'div[role="listitem"]',
            ]
            chats = []
            for sel in chat_selectors:
                chats = await self._page.query_selector_all(sel)
                if chats:
                    break

            for chat in chats[:10]:
                unread = None
                unread_selectors = [
                    'span[aria-label*="unread"]',
                    'span[data-testid*="unread"]',
                    'span[data-testid="icon-unread-count"]',
                    'div[title*="unread"]',
                ]
                for sel in unread_selectors:
                    unread = await chat.query_selector(sel)
                    if unread:
                        break

                if not unread:
                    continue

                try:
                    await chat.click()
                    await asyncio.sleep(0.6)
                except Exception:
                    continue

                msg_selectors = [
                    'div[data-testid="msg-container"]',
                    'div[data-pre-plain-text]',
                    'div.copyable-text',
                ]
                msgs = []
                for sel in msg_selectors:
                    msgs = await self._page.query_selector_all(sel)
                    if msgs:
                        break

                if msgs:
                    last = msgs[-1]
                    text = (await last.text_content() or "").strip()
                    if text and len(text) < 2000:
                        mid = f"{text[:60]}"
                        if mid not in self._processed_ids:
                            self._processed_ids.add(mid)
                            sender = "unknown"
                            header_selectors = [
                                'header span[title]',
                                'header div[title]',
                                'div[data-testid="conversation-info-header"] span',
                            ]
                            for sel in header_selectors:
                                el = await self._page.query_selector(sel)
                                if el:
                                    sender = (await el.get_attribute("title") or
                                              await el.text_content() or "unknown")
                                    break
                            messages.append({"phone": sender.strip(), "message": text[:800]})
                            print(f"[WhatsApp] New message from {sender.strip()}: {text[:80]}...")
        except Exception as e:
            print(f"[WhatsApp] Poll error: {e}")

        if len(self._processed_ids) > 5000:
            self._processed_ids.clear()

        return messages


whatsapp = WhatsAppClient()


@asynccontextmanager
async def lifespan(a: FastAPI):
    await whatsapp.start()
    asyncio.create_task(poll_inbound())
    yield
    await whatsapp.stop()


app = FastAPI(title="WhatsApp Service", lifespan=lifespan)


@app.post("/send", response_model=SendResponse)
async def send_message(req: SendRequest):
    phone = req.recipient.strip()
    if not phone.startswith("+"):
        phone = f"+57{phone}" if not phone.startswith("57") else f"+{phone}"

    if whatsapp._ready:
        result = await whatsapp.send_message(phone, req.message)
        if result == "sent":
            return SendResponse(status="sent", detail=f"Mensaje enviado a {phone}")
        return SendResponse(status="error", detail=result)

    return SendResponse(
        status="faked",
        detail=f"[FAKED] Mensaje a {phone}: {req.message[:80]}...",
    )


@app.post("/simulate-inbound")
async def simulate_inbound(req: SimulateInboundRequest):
    msg_id = f"{req.phone}-{req.message[:30]}-{time.time()}"
    if msg_id in seen_messages:
        return {"status": "duplicate"}
    seen_messages.add(msg_id)
    inbound_queue.append({"phone": req.phone, "message": req.message})
    return {"status": "queued"}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "faked_mode": FAKED_MODE,
        "agent_url": AGENT_URL,
        "whatsapp_ready": whatsapp._ready,
        "headless": HEADLESS,
    }


@app.get("/qr-code")
async def qr_code():
    if not whatsapp._page:
        return {"error": "browser not started"}
    try:
        screenshot = await whatsapp._page.screenshot(type="png")
        return Response(content=screenshot, media_type="image/png")
    except Exception:
        return {"error": "screenshot failed", "hint": "Check whatsapp_qr.png in the service directory"}


@app.get("/debug-chats")
async def debug_chats():
    if not whatsapp._page:
        return {"error": "browser not ready"}
    try:
        chats_text = await whatsapp._page.evaluate("""() => {
            const items = document.querySelectorAll('div[role="listitem"]');
            return Array.from(items).slice(0, 10).map(el => {
                const texts = el.innerText.split('\\n').slice(0, 3);
                return texts.join(' | ');
            });
        }""")
        return {"chats": chats_text}
    except Exception as e:
        return {"error": str(e)}


async def poll_inbound():
    while True:
        while inbound_queue:
            msg = inbound_queue.pop(0)
            await _forward_to_agent(msg["phone"], msg["message"], "whatsapp")

        if whatsapp._ready:
            real_msgs = await whatsapp.poll_messages()
            for msg in real_msgs:
                await _forward_to_agent(msg["phone"], msg["message"], "whatsapp")

        await asyncio.sleep(POLL_INTERVAL)


async def _forward_to_agent(identifier: str, message: str, channel: str) -> None:
    user_id = identifier
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{AGENT_URL}/api/users",
                json={"phone_number": identifier, "channel": channel},
            )
            user_data = r.json()
            user_id = user_data.get("user_id", identifier)
    except Exception:
        pass

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(
                f"{AGENT_URL}/api/chat/{user_id}",
                json={"message": message, "channel": channel},
            )
            resp_data = r.json()
            response_text = resp_data.get("response", "")
            if response_text and whatsapp._ready:
                await whatsapp.send_message(identifier, response_text)
            elif response_text:
                print(f"[WhatsApp] Response (not sent — browser not ready): {response_text[:100]}...")
    except Exception:
        inbound_queue.insert(0, {"phone": identifier, "message": message})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
