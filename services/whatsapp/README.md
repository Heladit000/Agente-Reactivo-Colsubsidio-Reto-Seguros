# WhatsApp Service

Microservice that connects David (the Colsubsidio insurance agent) to WhatsApp Web — sends and receives real WhatsApp messages via Playwright browser automation. Session persists across restarts (no re-scan needed). Designed to be extracted into its own repository.

## Architecture

```
┌──────────────┐     POST /send      ┌─────────────────────┐
│  Core Agent  │◄────────────────────│  WhatsApp Service    │
│  (port 8000) │────────────────────►│  (port 8001)         │
│              │  POST /api/chat     │                      │
│              │                     │  Playwright browser  │
│              │                     │  (WhatsApp Web)      │
└──────────────┘                     └─────────────────────┘
```

**Outbound:** `POST /send` → Playwright navigates to WhatsApp Web chat, types message, presses Enter.
**Inbound:** Playwright polls the chat list DOM for unread indicators → reads last message → forwards to agent.
**Auth:** Persistent browser context. Scan QR code once. Session stored in `./whatsapp_session/`.

## Quick Start

```bash
cp .env.example .env
# Leave FAKED_MODE=false for real WhatsApp
pip install -r requirements.txt
playwright install chromium   # one-time browser download
python main.py                # starts on :8001
```

**First run:** A Chromium window opens at web.whatsapp.com. Scan the QR code with your phone's WhatsApp. Session saves automatically. **Subsequent runs** re-use the saved session — no re-scan needed.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `AGENT_URL` | `http://localhost:8000` | Core agent URL |
| `PORT` | `8001` | Service port |
| `POLL_INTERVAL_SECONDS` | `15` | WhatsApp DOM polling interval |
| `FAKED_MODE` | `false` | Set to `true` to skip browser — uses `/simulate-inbound` for dev |
| `WHATSAPP_SESSION_DIR` | `./whatsapp_session` | Browser session storage (QR scan data) |
| `WHATSAPP_HEADLESS` | `false` | Set to `true` to run browser invisible (only works after initial QR scan) |

## Endpoints

### POST /send
Send a WhatsApp message. Phone numbers auto-normalize to Colombian format (+57 prefix).

```json
{
  "recipient": "+573001234567",
  "message": "¡Hola Nicolas! Soy David de Colsubsidio..."
}
```

### POST /simulate-inbound
Simulate an incoming WhatsApp message (works in both faked and real mode).

```json
{
  "phone": "+573001234567",
  "message": "Me interesa el seguro de auto"
}
```

### GET /health
```json
{
  "status": "ok",
  "faked_mode": false,
  "agent_url": "http://localhost:8000",
  "whatsapp_ready": true,
  "headless": false
}
```

`whatsapp_ready` is `false` until the QR code has been scanned and WhatsApp Web fully loads.

## Flow

```
OUTBOUND:
  External system → POST /send
  → Playwright navigates to web.whatsapp.com/send?phone={phone}
  → Waits for chat to load
  → Fills message in contenteditable div
  → Presses Enter to send

INBOUND:
  1. Polls WhatsApp Web DOM every 15s
  2. Checks chat list for unread indicators
  3. Opens each unread chat, reads last message
  4. Deduplicates by content hash
  5. Resolves phone → user_id via POST /api/users on the agent
  6. Forwards message to POST /api/chat/{user_id} with channel="whatsapp"
```

## Headless Mode

Once you've scanned the QR code at least once in headed mode, you can switch to headless:

```bash
WHATSAPP_HEADLESS=true python main.py
```

The browser runs invisibly. Set this in `.env` for server deployments. The `./whatsapp_session/` directory must contain a valid session from a prior headed run.

## Requirements

- `playwright` — browser automation
- `fastapi`, `uvicorn`, `httpx` — HTTP framework
- `python-dotenv` — environment loading

Browser dependency (auto-installed by `make whatsapp-up`):
```bash
playwright install chromium --with-deps
```
