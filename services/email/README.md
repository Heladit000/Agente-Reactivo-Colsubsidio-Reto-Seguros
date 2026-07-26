# Email Service

Microservice that connects David (the Colsubsidio insurance agent) to Gmail inboxes — sends and receives real emails via SMTP and IMAP. Designed to be extracted into its own repository.

## Architecture

```
┌──────────────┐     POST /send      ┌─────────────────────┐
│  Core Agent  │◄────────────────────│  Email Service       │
│  (port 8000) │────────────────────►│  (port 8002)         │
│              │  POST /api/chat     │                      │
│              │                     │  yagmail (SMTP send) │
│              │                     │  imaplib (IMAP poll) │
└──────────────┘                     └─────────────────────┘
```

**Outbound:** `POST /send` → `yagmail.send()` via Gmail SMTP.
**Inbound:** IMAP polling every 15s → parses unseen emails → forwards to agent via `POST /api/chat/{user_id}`.

## Quick Start

```bash
cp .env.example .env
# Edit .env — set FAKED_MODE=false, GMAIL_USER, GMAIL_APP_PASSWORD
pip install -r requirements.txt
python main.py   # starts on :8002
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `AGENT_URL` | `http://localhost:8000` | Core agent URL |
| `PORT` | `8002` | Service port |
| `POLL_INTERVAL_SECONDS` | `15` | IMAP polling interval |
| `FAKED_MODE` | `false` | Set to `true` to skip real Gmail — uses `/simulate-inbound` for dev |
| `GMAIL_USER` | — | Gmail address for send/receive |
| `GMAIL_APP_PASSWORD` | — | Gmail app password (enable 2FA, then generate at myaccount.google.com/apppasswords) |

## Endpoints

### POST /send
Send an email. In faked mode, logs to console instead of real delivery.

```json
{
  "recipient": "nicolas@email.com",
  "message": "Estimado Nicolas,\n\nSoy David, asesor de seguros de Colsubsidio...",
  "subject": "Colsubsidio - Recomendación de seguros"
}
```

### POST /simulate-inbound
Simulate an incoming email (works in both faked and real mode for dev testing).

```json
{
  "email": "nicolas@email.com",
  "message": "Me interesa el seguro familiar"
}
```

### GET /health
```json
{
  "status": "ok",
  "faked_mode": false,
  "agent_url": "http://localhost:8000",
  "gmail_configured": true
}
```

## Flow

```
OUTBOUND:
  External system → POST /send → yagmail sends via Gmail SMTP

INBOUND:
  1. IMAP polls inbox every 15s for UNSEEN messages
  2. Parses sender email + plain text body
  3. Deduplicates by message content hash
  4. Resolves email → user_id via POST /api/users on the agent
  5. Forwards message to POST /api/chat/{user_id} with channel="email"
  6. Marks email as SEEN in Gmail after processing
```

## Gmail Setup

1. Enable 2-Factor Authentication on the Gmail account
2. Go to myaccount.google.com/apppasswords
3. Generate an app password for "Mail"
4. Copy the 16-character password into `.env` as `GMAIL_APP_PASSWORD`

The app password bypasses 2FA for programmatic SMTP/IMAP access.

## Production

When FAKED_MODE=false with valid Gmail credentials:
- Real emails are sent via SMTP
- Real incoming emails are polled via IMAP
- `/simulate-inbound` is still available for testing alongside real polling
- The `seen_uids` cache prevents duplicate processing of the same email
