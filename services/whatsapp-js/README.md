# WhatsApp JS Service

Node.js microservice using [`whatsapp-web.js`](https://github.com/wwebjs/whatsapp-web.js) — a proper WhatsApp Web library with event-driven message handling, QR auth persistence, and native message sending.

**Replaces the Python Playwright version.** Extracted into its own repository.

## Why whatsapp-web.js

| Feature | Playwright (Python) | whatsapp-web.js (Node) |
|---|---|---|
| Message receiving | DOM polling (fragile) | Native `message` event |
| Auth persistence | Manual cookie reuse | Built-in `LocalAuth` |
| Sending | CSS selector + Enter | `client.sendMessage()` |
| Reconnection | Manual | Automatic |
| QR scanning | Screenshot saving | Terminal QR + screenshot |

## Quick Start

```bash
npm install
cp .env.example .env
node index.js
```

First run shows a QR code in the terminal and saves `whatsapp_qr.png`. Scan with WhatsApp on your phone. Session persists in `whatsapp_session/`.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `AGENT_URL` | `http://localhost:8000` | Core agent URL |
| `PORT` | `8001` | Service port |
| `FAKED_MODE` | `false` | Skip real WhatsApp |
| `WHATSAPP_HEADLESS` | `false` | Headless browser mode |

## Endpoints

Same as the Python version: `POST /send`, `POST /simulate-inbound`, `GET /health`, `GET /qr-code`.
