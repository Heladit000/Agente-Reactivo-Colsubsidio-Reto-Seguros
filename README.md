# 🛡️ David — Asesor Digital de Seguros Colsubsidio

> Agente conversacional con IA que actúa como asesor de seguros para **Colsubsidio**, la caja de compensación familiar colombiana. Multi-canal (WhatsApp, Email, Web). Potenciado por DeepSeek V4. Motor de recomendación real con puntuación estadística.

<p align="center">
  <img src="https://img.shields.io/badge/python-3.12-blue" alt="Python 3.12">
  <img src="https://img.shields.io/badge/fastapi-0.140-green" alt="FastAPI">
  <img src="https://img.shields.io/badge/postgresql-16-blue" alt="PostgreSQL 16">
  <img src="https://img.shields.io/badge/tests-4%2F4%20passing-brightgreen" alt="Tests">
</p>

---


## 🎥 Demo

📺 [Ver video de demostración](https://drive.google.com/drive/folders/1-7VS6aGKLxctdjDGZVLGfRmYa5e4j5XM?usp=sharing)

## 📖 Tabla de Contenido

- [Arquitectura](#-arquitectura)
- [Flujo de Conversación](#-flujo-de-conversación)
- [Arranque Rápido](#-arranque-rápido)
- [API del Agente](#-api-del-agente)
- [Motor de Recomendación](#-motor-de-recomendación)
- [Canales](#-canales)
- [Comandos Makefile](#-comandos-makefile)
- [Estructura del Proyecto](#-estructura-del-proyecto)
- [Pruebas](#-pruebas)
- [Variables de Entorno](#-variables-de-entorno)
- [English](#-english)

---

## 🏗 Arquitectura

```mermaid
graph TB
    subgraph Canales["📱 Canales de Entrada"]
        WA[WhatsApp<br/>whatsapp-web.js<br/>:8001]
        EM[Email<br/>IMAP + yagmail<br/>:8002]
        WEB[Web Chat<br/>FastAPI HTML<br/>:8000]
        DBG[Dashboard<br/>Debug + Campañas<br/>:8000]
    end

    subgraph Agente["🧠 Agente Principal :8000"]
        RT[ReAct Loop<br/>10 turnos máx]
        TOOLS[Tool Registry<br/>8 herramientas]
        LLM[DeepSeek V4 Pro<br/>LLMClient]
        CTX[Contexto<br/>Perfil + Pipeline + Chat]
    end

    subgraph Motor["🎯 Motor de Recomendación :8003"]
        HYP[Hipótesis de Negocio<br/>6 necesidades × pesos estadísticos]
        RANK[Ranking<br/>score + confianza + razón]
        REG[Registro<br/>SQLite → reentrenable]
    end

    subgraph DB["💾 Almacenamiento"]
        PG[(PostgreSQL<br/>usuarios · chat · pipeline)]
        MTR[(SQLite<br/>catálogo · motor · pesos)]
    end

    WA -->|POST /api/chat| Agente
    EM -->|POST /api/chat| Agente
    WEB -->|POST /api/chat| Agente
    DBG -->|POST /branding| Agente

    Agente --> LLM
    LLM --> TOOLS
    TOOLS -->|get_recommendation| Motor
    TOOLS -->|fetch_catalog| PG

    Motor --> MTR
    Agente --> PG
```

## 🔄 Flujo de Conversación

```mermaid
stateDiagram-v2
    [*] --> F1_Apertura
    F1_Apertura --> F2_Diagnóstico: Usuario saluda
    F2_Diagnóstico --> F3_Recomendación: Usuario expresa necesidad
    F3_Recomendación --> F4_Objeciones: Usuario duda
    F3_Recomendación --> F5_Cierre: Usuario decide comprar
    F4_Objeciones --> F3_Recomendación: Objeción resuelta
    F5_Cierre --> Pago: generate_payment_link
    Pago --> [*]

    note right of F1_Apertura
        "Hola, soy David<br/>¿En qué te puedo ayudar?"
    end note

    note right of F3_Recomendación
        Motor de recomendación:<br/>14 campos de perfil<br/>→ top 3 productos<br/>con score y razón
    end note

    note right of F5_Cierre
        ❌ NUNCA: "un asesor<br/>se pondrá en contacto"
        ✅ SIEMPRE: enlace de pago
    end note
```

## 🚀 Arranque Rápido

### Requisitos
- Python 3.12+
- PostgreSQL 16
- Node.js 18+ (para WhatsApp)
- API key de DeepSeek

### Instalación

```bash
git clone <repo-url> && cd reactiveAgent
git submodule update --init   # clona el motor de recomendación

# Base de datos PostgreSQL
sudo -u postgres psql -f scripts/setup-db.sql

# Agente principal
make install
cp .env.example .env   # editar LLM_API_KEY

# Motor de recomendación
make motor-setup

# WhatsApp
make whatsapp-setup
```

### Ejecutar

```bash
# Terminal 1: Agente
make run-http

# Terminal 2: Motor de recomendación
make motor-up

# Terminal 3: WhatsApp
make whatsapp-up

# Terminal 4: Email (opcional)
make email-up
```

Abrí `http://localhost:8000/dashboard` para el panel de depuración y campañas outbound.

---

## 📡 API del Agente

### `POST /api/chat/{user_id}` — Enviar mensaje

```json
{ "message": "Quiero asegurar mi moto", "channel": "whatsapp" }
```

**Respuesta:** `{ "response": "Perfecto. Para tu moto tenemos dos planes..." }`

### `POST /api/branding-conversation` — Campaña outbound

```json
{
  "channel": "whatsapp",
  "profile_text": "Nicolás, 28 años, motociclista, vive en Bogotá, soltero",
  "name": "Nicolás Prieto",
  "phone": "+573176840751"
}
```

**Respuesta:** `{ "user_id": "abc-123...", "message": "¡Hola Nicolás! Soy David...", "is_returning_user": false }`

### `POST /api/users` — Crear/buscar usuario

```json
{ "phone_number": "573176840751", "channel": "whatsapp", "name": "Nicolás" }
```

### `GET /api/profile/{user_id}` — Perfil del usuario

### `GET /api/conversions/{user_id}` — Historial de compras

### `GET /api/catalog?category=vida` — Catálogo de productos

---

## 🎯 Motor de Recomendación

El motor en `services/motor/` (submódulo) no es mock — es un **sistema real de recomendación estadística**:

| Capa | Qué hace |
|------|----------|
| **Elegibilidad dura** | Descarta productos por edad (datos reales Chubb) |
| **6 necesidades** | Evalúa salud, familia, hogar, movilidad, mascotas, crédito — no solo la declarada |
| **Hipótesis con pesos** | Cada condición suma un peso entrenado al score del producto |
| **Bonificación** | +0.30 a productos de la necesidad declarada por el usuario |
| **Respaldo** | Si una necesidad no logra 3 candidatos, inyecta productos de respaldo con score bajo |

El resultado: 3 recomendaciones con `producto_id`, `nombre`, `score`, `confianza` (alta/media/baja), `razon` trazable a la hipótesis exacta que la disparó, y `categoria`.

**Endpoint:** `POST :8003/recomendar` — [contrato completo de 14 campos](services/motor/apuntes/PARA_NICOLAS.md)

Los pesos se reentrenan con datos reales acumulados: `make entrenar` (dentro de `services/motor/`).

---

## 📱 Canales

| Canal | Tono | Longitud máx | Estilo |
|-------|------|-------------|--------|
| **WhatsApp** | Informal, cercano, cálido | 800 chars | Slang colombiano, emojis ocasionales, líneas cortas |
| **Email** | Formal, respetuoso | Ilimitado | Saludo, cuerpo, firma. Usa "usted" |
| **Terminal / Web** | Profesional, amigable | Ilimitado | Español colombiano natural |

Usuarios unificados: mismo `user_id` para WhatsApp + Email. Teléfonos normalizados (solo dígitos). IDs internos de dispositivos vinculados resueltos vía `contact.id.user`.

---

## 📋 Comandos Makefile

```
make install         Crear venv + instalar dependencias
make test            Ejecutar todos los tests
make test-cov        Tests con reporte de cobertura
make lint            Ruff check + verificación de formato
make format          Auto-formatear código
make clean           Limpiar cachés y artefactos

make db-setup        Mostrar instrucciones de configuración de BD
make db-check        Verificar PostgreSQL + ejecutar migraciones
make db-reset        Eliminar todas las tablas (requiere RESET_DB=yes)

make run-term        Agente en modo terminal
make run-http        Servidor HTTP del agente (:8000)

make motor-setup     Instalar dependencias del motor + crear BD
make motor-up        API del motor de recomendación (:8003)

make whatsapp-setup  Instalar dependencias Node.js de WhatsApp
make whatsapp-up     Servicio WhatsApp (:8001)

make email-up        Servicio Email (:8002)

make all-up          Mostrar comandos para iniciar los 4 servicios
```

---

## 📁 Estructura del Proyecto

```
reactiveAgent/
├── src/
│   ├── agent/                    # ReAct loop + tool registry + tools
│   │   ├── react_loop.py         # Núcleo: loop de razonamiento, autoreparación de historia
│   │   ├── tool_registry.py      # 8 herramientas (catálogo, pago, perfil, etc.)
│   │   └── tools/                # Implementación de cada tool
│   ├── adapters/                 # Terminal, HTTP, páginas públicas, debug dashboard
│   ├── db/                       # Schema PostgreSQL + connection pool
│   ├── llm/                      # Cliente LLM (provider-agnostic) + prompts por canal
│   ├── mock_api/                 # Catálogo de productos (JSON)
│   ├── motor_recommender/        # Cliente HTTP del motor de recomendación
│   ├── models/                   # Dataclasses
│   ├── services/                 # ChatService + ProfileService
│   ├── config.py                 # Configuración desde variables de entorno
│   └── main.py                   # Punto de entrada (--mode terminal|http)
├── services/
│   ├── motor/                    # 🎯 Motor de recomendación (submódulo git)
│   ├── whatsapp-js/              # Servicio WhatsApp (whatsapp-web.js)
│   └── email/                    # Servicio Email (IMAP + yagmail)
├── scripts/                      # DB check + e2e test
├── tests/                        # Pytest (20 tests, mock LLM + mock DB)
├── Makefile                      # Build/run/test
├── pyproject.toml                # Configuración del proyecto Python
└── .env.example                  # Plantilla de variables de entorno
```

## 🧪 Pruebas

```bash
make test        # Tests unitarios con LLM y DB mockeados
make test-cov    # Con reporte de cobertura

# Test end-to-end (inicia el agente, simula conversaciones multi-turno,
# verifica continuidad de hilo, cambio de tema, preservación de identidad):
PYTHONPATH=. .venv/bin/python scripts/e2e_test.py --verbose
```

---

## 🔧 Variables de Entorno

| Variable | Default | Descripción |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://lmg@/colsubsidio` | Conexión PostgreSQL (peer auth) |
| `LLM_API_KEY` | — | API key de DeepSeek |
| `LLM_BASE_URL` | `https://api.deepseek.com` | URL base del proveedor LLM |
| `LLM_MODEL` | `deepseek-v4-pro` | Nombre del modelo |
| `LLM_MAX_CONCURRENCY` | `5` | Máx. llamadas concurrentes al LLM |
| `AGENT_URL` | `http://localhost:8000` | URL del agente para microservicios |
| `MOTOR_URL` | `http://localhost:8003` | URL del motor de recomendación |
| `STALE_CONVERSATION_DAYS` | `30` | Días para considerar conversación fría |

---

# 🇬🇧 English

## David — Colsubsidio Digital Insurance Advisor

Conversational AI agent acting as an insurance sales representative for **Colsubsidio**, the Colombian family compensation fund. Multi-channel (WhatsApp, Email, Web). Powered by DeepSeek V4. Real statistical recommendation engine.

## Architecture

```mermaid
graph TB
    subgraph Channels["Input Channels"]
        WA[WhatsApp :8001]
        EM[Email :8002]
        WEB[Web Chat :8000]
        DBG[Debug Dashboard :8000]
    end

    subgraph Core["Core Agent :8000"]
        LLM[DeepSeek V4 Pro]
        TOOLS[8 Tools<br/>catalog · payment · profile]
        HIST[Self-healing<br/>chat history]
    end

    subgraph Engine["Recommendation Engine :8003"]
        RULES[Business Hypotheses<br/>6 needs × trained weights]
        SCORE[scored + ranked<br/>with confidence & reason]
    end

    WA & EM & WEB & DBG --> Core
    Core --> Engine
```

## Conversation Flow

```
Fase 1: Apertura  →  "Hello, I'm David. How can I help?"
Fase 2: Diagnosis →  Understand user needs before offering products
Fase 3: Recommend →  Real engine: 14 profile fields → top 3 products
Fase 4: Objections →  Handle concerns with concrete information
Fase 5: Close      →  Generate payment link → share it → NEVER say "someone will call you"
```

## Quick Start

```bash
git clone <repo-url> && cd reactiveAgent
git submodule update --init
make install && cp .env.example .env   # set LLM_API_KEY
make motor-setup                       # recommendation engine
make whatsapp-setup                    # WhatsApp dependencies

# Run (4 terminals):
make run-http      # agent :8000
make motor-up      # engine :8003
make whatsapp-up   # WhatsApp :8001
make email-up      # Email :8002 (optional)
```

## Core API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/chat/{user_id}` | POST | Send message, get David's response |
| `/api/branding-conversation` | POST | Outbound campaign — AI writes the opening |
| `/api/users` | POST | Create or find user by phone/email |
| `/api/profile/{user_id}` | GET | Dynamic user profile |
| `/api/conversions/{user_id}` | GET | Purchase history |

## Recommendation Engine

Real statistical engine (not mock) at `services/motor/`:
- **Hard eligibility** — age-based product exclusion (real Chubb data)
- **6 needs evaluated** — not just the one the user declared
- **Weighted hypotheses** — each condition adds its trained weight to product score
- **+0.30 bonus** for products matching the user's declared need
- **Always 3 results** with `product_id`, `name`, `score`, `confidence` (high/medium/low), `reason` traceable to the exact hypothesis

## Channels

| Channel | Tone | Max Length | Style |
|---------|------|------------|-------|
| **WhatsApp** | Informal, warm | 800 chars | Colombian slang, occasional emojis |
| **Email** | Formal, respectful | Unlimited | Salutation, body, signature. Uses "usted" |
| **Terminal / Web** | Professional, friendly | Unlimited | Natural Colombian Spanish |

Users deduplicated across channels. Phones normalized to digits-only. Linked-device internal IDs resolved via `contact.id.user`.

## Commands

```
make install    make test       make run-http
make motor-up   make whatsapp-up make email-up
make db-reset   make lint       make format
```

## Project Structure

```
src/agent/       ReAct loop + tools
src/adapters/    Terminal, HTTP, debug dashboard
src/llm/         LLM client + channel prompts
src/motor_*/     Recommendation engine HTTP client
services/        WhatsApp JS, Email Python, Motor (submodule)
tests/           Pytest suite + e2e thread-health tests
```

## Testing

```bash
make test        # Unit tests (mocked LLM + DB)
make test-cov    # With coverage

# E2E: multi-turn thread health
PYTHONPATH=. .venv/bin/python scripts/e2e_test.py --verbose
```

## Environment

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql://lmg@/colsubsidio` | PostgreSQL connection |
| `LLM_API_KEY` | — | DeepSeek API key |
| `LLM_MODEL` | `deepseek-v4-pro` | Model name |
| `MOTOR_URL` | `http://localhost:8003` | Recommendation engine URL |
| `STALE_CONVERSATION_DAYS` | `30` | Days before conversation considered cold |

---

<p align="center"><b>Colsubsidio</b> — Caja de Compensación Familiar desde 1957</p>
