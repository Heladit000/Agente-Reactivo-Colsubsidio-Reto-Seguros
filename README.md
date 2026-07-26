# David — Colsubsidio Insurance Agent

Conversational AI agent that acts as an insurance sales representative for **Colsubsidio**, the Colombian family compensation fund. Powered by DeepSeek V4, built with a custom async ReAct agent loop with tool-calling. Multi-channel ready with independent faked microservices for WhatsApp and Email.

## Architecture

```
┌──────────────────────┐          ┌──────────────────────┐
│  WhatsApp Service    │◄─────────│  Core Agent          │
│  pywhatkit (port 01) │──POST───►│  FastAPI (port 8000) │
│  polling inbound     │ /api/chat│                      │
└──────────────────────┘          │  POST /api/chat      │
                                  │  POST /api/branding  │
┌──────────────────────┐          │  POST /api/users     │
│  Email Service       │◄─────────│  GET  /api/profile   │
│  yagmail (port 8002) │──POST───►│  GET  /api/converts  │
│  IMAP polling        │ /api/chat│                      │
└──────────────────────┘          └──────────────────────┘
```

**Core Agent:** Stateless per-request, channel-agnostic LLM reasoning engine.
**Channel Services:** Independent microservices. Each normalizes platform-specific I/O into `user_id + message` and calls the agent via HTTP. Run on separate ports, fully decoupled — ready to be extracted into separate repositories.

## Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL 16 (local, running)
- DeepSeek API key

### 1. Database Setup
```bash
sudo -u postgres psql -f scripts/setup-db.sql
```

Creates the `colsubsidio` database and `lmg` role with peer auth via Unix socket. No password needed after this step.

### 2. Install & Configure
```bash
make install
cp .env.example .env
# Edit .env — set your LLM_API_KEY (DeepSeek)
```

### 3. Verify & Run
```bash
make db-check    # validates DB connection + auto-creates tables
make run-http    # starts agent on :8000
make run-term    # or terminal mode
```

## Makefile Commands

```
make install       create venv + install deps
make test          run all tests
make test-cov      tests + coverage report
make lint          ruff check + format verification
make format        auto-format code
make clean         remove caches and build artifacts
make db-setup      print DB setup instructions
make db-check      verify PostgreSQL + run migrations
make db-reset      drop all tables and recreate schema
make run-term      run agent in terminal mode
make run-http      start core agent on :8000
make whatsapp-up   start WhatsApp faked service on :8001
make email-up      start Email faked service on :8002
make all-up        print commands to start all three services
```

## Core Agent API

### POST /api/chat/{user\_id}
User sends a message, David responds.
```json
{ "message": "Quiero un seguro de auto", "channel": "whatsapp" }
```

### POST /api/branding-conversation
Bot initiates a conversation (marketing flow). Accepts a profile paragraph and returns David's opening message.
```json
{
  "channel": "whatsapp",
  "profile_text": "Nicolas, 35 años, 2 hijos, dueño de carro, ingeniero en Bogotá",
  "name": "Nicolas",
  "phone": "+573001234567"
}
```

**Response:**
```json
{
  "user_id": "abc-123...",
  "message": "¡Hola Nicolas! Soy David de Colsubsidio. Viendo tu perfil...",
  "is_returning_user": false
}
```

### POST /api/users
Create or find a user by phone number or email.
```json
{ "phone_number": "+573001234567", "channel": "whatsapp" }
```

### GET /api/profile/{user\_id}
Returns the dynamic JSONB user profile and binnacle.

### GET /api/conversions/{user\_id}
Returns purchase/rejection history.

## Channel-Aware Conversation Styles

David adapts his tone, length, and formatting to each channel:

| Channel | Style | Max Length | Emoji | Format |
|---|---|---|---|---|
| `whatsapp` | Informal, concise, warm | 800 chars | Yes | Short lines, Colombian slang |
| `email` | Formal, structured | Unlimited | No | Salutation, body, signature |
| `terminal` | Professional, friendly | Unlimited | No | Colombian Spanish, natural |

Pass the `channel` field in every chat request. The agent selects the appropriate system prompt automatically.

## Multi-Channel Identity

Users are deduplicated across channels:

- Same user with a phone number (WhatsApp) and email (Email) → single `user_id`
- Identifiers are merged: a user found via phone can later add an email without creating a duplicate
- `last_active_at` tracks recency: if > 30 days since last message, David re-introduces himself

## Faked Microservices

Two standalone FastAPI apps in `services/`. Each is independent and ready to become its own repository.

**WhatsApp (port 8001):** `POST /send`, `POST /simulate-inbound`, `GET /health`
**Email (port 8002):** `POST /send`, `POST /simulate-inbound`, `GET /health`

Both run in `FAKED_MODE=true` by default — no real platform credentials needed for development. See `services/whatsapp/README.md` and `services/email/README.md` for details.

## Running All Services

```bash
# Terminal 1: core agent
make run-http

# Terminal 2: WhatsApp
make whatsapp-up

# Terminal 3: Email
make email-up

# Test branding flow (bot initiates)
curl -X POST http://localhost:8000/api/branding-conversation \
  -H 'Content-Type: application/json' \
  -d '{"channel":"whatsapp","profile_text":"Nicolas, 35 años, 2 hijos, dueño de carro","name":"Nicolas","phone":"+573001234567"}'

# Simulate inbound WhatsApp message
curl -X POST http://localhost:8001/simulate-inbound \
  -H 'Content-Type: application/json' \
  -d '{"phone":"+573001234567","message":"Me interesa lo del seguro de auto"}'
```

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://lmg@/colsubsidio` | PostgreSQL connection (peer auth via Unix socket) |
| `LLM_API_KEY` | — | DeepSeek API key |
| `LLM_BASE_URL` | `https://api.deepseek.com` | LLM provider base URL |
| `LLM_MODEL` | `deepseek-v4-pro` | Model name |
| `LLM_MAX_CONCURRENCY` | `5` | Max concurrent LLM calls (asyncio semaphore) |
| `AGENT_URL` | `http://localhost:8000` | Core agent URL for faked services |
| `STALE_CONVERSATION_DAYS` | `30` | Days before a conversation is considered stale |

## Project Structure

```
reactiveAgent/
├── src/                          # Core agent
│   ├── agent/                    # ReAct loop + tool registry + tools
│   ├── adapters/                 # Terminal + HTTP adapters
│   ├── db/                       # PostgreSQL schema + connection pool
│   ├── llm/                      # LLM client (provider-agnostic) + prompts
│   ├── mock_api/                 # Mock catalog + triangulation (JSON)
│   ├── models/                   # Pydantic-style dataclasses
│   ├── services/                 # Chat orchestrator + profile extraction
│   ├── config.py                 # Environment configuration
│   └── main.py                   # Entry point (--mode terminal|http)
├── services/                     # Channel microservices (independent repos)
│   ├── whatsapp/                 # WhatsApp faked service
│   └── email/                    # Email faked service
├── scripts/                      # DB setup + check scripts
├── tests/                        # Pytest test suite
├── Makefile                      # Build/run/test commands
├── pyproject.toml                # Python project config
└── .env.example                  # Environment template
```

## Testing

```bash
make test       # 20 tests, mock LLM + mock DB, no real API calls
make test-cov   # with coverage report
```

## License

Internal — Colsubsidio.
