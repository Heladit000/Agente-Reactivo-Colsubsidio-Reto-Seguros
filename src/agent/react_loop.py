import json
import re
import traceback
from typing import Any

import asyncpg

from src.agent.tool_registry import ToolRegistry
from src.llm.client import LLMClient
from src.llm.prompts import (
    BRANDING_INSTRUCTION,
    CHANNEL_PROMPTS,
    TOOLS,
    USER_CONTEXT_TEMPLATE,
)
from src.mock_api.client import MockAPIClient
from src.services.profile_service import ProfileService

MAX_TURNS = 10

META_PATTERNS = [
    r"^He enviado\s+(el|un|la)\s+(mensaje|correo|email)",
    r"^I have sent\s+(the|a)\s+(message|email)",
    r"El (correo|mensaje|email) incluye:",
    r"^The (message|email) includes:",
]

ANTI_META_RULE = (
    "\n\nREGLAS CRÍTICAS DE RESPUESTA:\n"
    "- NUNCA escribas sobre lo que hiciste, enviaste, o vas a hacer. "
    "NO digas 'He enviado...', 'El correo incluye...', 'I have sent...', "
    "ni NINGUNA descripción de tus acciones.\n"
    "- Escribe SIEMPRE como si estuvieras hablando DIRECTAMENTE con el usuario.\n"
    "- Tu respuesta es el mensaje que el usuario VA A LEER, no una descripción de lo que hiciste."
)


def _is_meta_description(content: str) -> bool:
    if not content or len(content) < 10:
        return False
    text = content.strip()
    for pattern in META_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False


def _filter_chat_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    removed = 0
    for msg in messages:
        if msg.get("role") == "assistant":
            content = msg.get("content", "")
            if _is_meta_description(str(content)):
                removed += 1
                continue
        filtered.append(msg)
    if removed:
        print(f"[react_loop] _filter_chat_history: removed {removed} meta-description messages "
              f"({len(messages)} → {len(filtered)})")
    return filtered

def _estimate_tokens(messages: list[dict[str, Any]]) -> int:
    """Rough token estimate: ~4 chars per token for Spanish/English."""
    total = 0
    for msg in messages:
        content = msg.get("content", "")
        total += len(str(content))
        if msg.get("tool_calls"):
            total += len(str(msg["tool_calls"]))
    return total // 4


PIPELINE_STEPS = {
    "new": 0,
    "discovery": 1,
    "recommending": 2,
    "negotiating": 3,
    "closing": 4,
    "won": 5,
    "declined": 5,
    "abandoned": 5,
    "follow_up": 5,
}


MAX_HISTORY_MESSAGES = 30  # hard cap to prevent context overflow


async def _load_chat_history(user_id: str, pool: asyncpg.Pool, limit: int = 50) -> list[dict[str, Any]]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT role, content, metadata FROM chat_messages "
            "WHERE user_id = $1 ORDER BY created_at DESC LIMIT $2",
            user_id,
            limit,
        )
    if not rows:
        return []

    messages: list[dict[str, Any]] = []
    for row in reversed(rows):
        msg: dict[str, Any] = {"role": row["role"], "content": row["content"]}
        meta = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]
        if meta:
            if meta.get("tool_calls"):
                msg["tool_calls"] = meta["tool_calls"]
            if meta.get("tool_call_id"):
                msg["tool_call_id"] = meta["tool_call_id"]
            if meta.get("tool_name"):
                msg["tool_name"] = meta["tool_name"]
        messages.append(msg)

    return _repair_chat_history(messages)


def _repair_chat_history(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Self-healing chat history repair. Attacked from corruptions caused by
    partial writes, retries, crashed LLM calls, or tool execution failures.
    Returns a clean message list ready for the LLM.
    """
    original_len = len(messages)
    repaired: list[dict[str, Any]] = []
    removed_duplicates = 0
    removed_orphan_tools = 0
    removed_empty_assistant = 0

    # Build a set of valid tool_call_ids that have corresponding tool responses
    valid_tool_ids: set[str] = set()
    for m in messages:
        if m.get("role") == "tool" and m.get("tool_call_id"):
            valid_tool_ids.add(m["tool_call_id"])

    # Track the last user message content to dedup consecutive duplicates
    last_user_content = ""

    for m in messages:
        role = m.get("role", "")

        # --- Repair 1: remove duplicate consecutive user messages ---
        if role == "user":
            content = str(m.get("content", ""))
            if content == last_user_content:
                removed_duplicates += 1
                continue
            last_user_content = content

        # --- Repair 2: strip orphaned tool_calls from assistant ---
        if role == "assistant" and m.get("tool_calls"):
            m_tool_ids = {tc["id"] for tc in m["tool_calls"]}
            orphans = m_tool_ids - valid_tool_ids
            if orphans:
                del m["tool_calls"]
                # If the message now has no content either, drop it
                if not m.get("content") or not str(m["content"]).strip():
                    removed_empty_assistant += 1
                    continue

        # --- Repair 3: remove orphaned tool messages (no parent assistant) ---
        if role == "tool":
            tc_id = m.get("tool_call_id")
            # Check if there's an assistant message with this tool_call_id
            has_parent = any(
                am.get("role") == "assistant"
                and am.get("tool_calls")
                and any(tc["id"] == tc_id for tc in am.get("tool_calls", []))
                for am in repaired
            )
            if not has_parent:
                removed_orphan_tools += 1
                continue

        # --- Repair 4: remove assistant messages with no content & no tool_calls ---
        if (
            role == "assistant"
            and not m.get("tool_calls")
            and (not m.get("content") or not str(m["content"]).strip())
        ):
            removed_empty_assistant += 1
            continue

        repaired.append(m)

    # --- Truncate to max ---
    if len(repaired) > MAX_HISTORY_MESSAGES:
        # Keep the most recent messages
        repaired = repaired[-MAX_HISTORY_MESSAGES:]

    # --- Report ---
    total_removed = (
        removed_duplicates + removed_orphan_tools + removed_empty_assistant
    )
    if total_removed > 0:
        print(
            f"[react_loop] _repair_chat_history: {original_len} → {len(repaired)} "
            f"(dupes={removed_duplicates} orphan_tools={removed_orphan_tools} "
            f"empty_asst={removed_empty_assistant})"
        )

    return repaired


async def _load_profile(user_id: str, pool: asyncpg.Pool) -> dict[str, Any]:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT profile FROM user_profiles WHERE user_id = $1", user_id
        )
    if row is None:
        return {}
    return json.loads(row["profile"]) if isinstance(row["profile"], str) else row["profile"]


def _build_profile_summary(profile: dict[str, Any]) -> str:
    if not profile:
        return "No hay información de perfil disponible aún. Debes hacer preguntas para conocer al usuario."
    lines = []
    for key, value in profile.items():
        key_display = key.replace("_", " ").title()
        if isinstance(value, bool):
            lines.append(f"- {key_display}: {'Sí' if value else 'No'}")
        elif isinstance(value, (int, float)):
            lines.append(f"- {key_display}: {value}")
        else:
            lines.append(f"- {key_display}: {value}")
    return "\n".join(lines)


async def _save_message(
    user_id: str,
    role: str,
    content: str,
    metadata: dict[str, Any] | None,
    pool: asyncpg.Pool,
    channel: str = "terminal",
) -> None:
    meta_json = json.dumps(metadata) if metadata else "{}"
    async with pool.acquire() as conn:
        # --- Dedup: don't save the exact same user message twice in a row ---
        if role == "user":
            row = await conn.fetchrow(
                "SELECT content FROM chat_messages "
                "WHERE user_id = $1 AND role = 'user' "
                "ORDER BY created_at DESC LIMIT 1",
                user_id,
            )
            if row and row["content"] == content:
                print(
                    f"[react_loop] _save_message: skipping duplicate user message "
                    f"\"{content[:60].replace(chr(10), ' ')}\""
                )
                return

        await conn.execute(
            "INSERT INTO chat_messages (user_id, role, content, metadata, channel) "
            "VALUES ($1, $2, $3, $4, $5)",
            user_id, role, content, meta_json, channel,
        )


async def run_agent_loop(
    user_id: str,
    pool: asyncpg.Pool,
    mock_api: MockAPIClient,
    llm: LLMClient,
    user_message: str,
    profile_service: ProfileService,
    channel: str = "terminal",
    is_branding: bool = False,
    extra_instruction: str = "",
    current_pipeline_state: dict | None = None,
) -> str:
    system_prompt = CHANNEL_PROMPTS.get(channel, CHANNEL_PROMPTS["terminal"]) + ANTI_META_RULE

    # If the pipeline is past discovery, prepend an OVERRIDE that takes
    # precedence over the system prompt's Fase 1/2 rules. This must go
    # BEFORE the rest of the system prompt so the LLM sees it first.
    pipeline_for_override = current_pipeline_state or await _load_pipeline_state(user_id, pool)
    pipeline_state_name = pipeline_for_override.get("state", "new") if pipeline_for_override else "new"
    if pipeline_state_name not in ("new", "discovery"):
        system_prompt = (
            "⚠️ OVERRIDE — INSTRUCCIÓN PRIORITARIA:\n"
            "La conversación YA está avanzada. El usuario YA recibió una oferta "
            "de seguros con precios y productos específicos.\n"
            "• NO te presentes. NO digas 'Soy David, asesor de...' ni 'Mi nombre es David'.\n"
            "• NO preguntes '¿en qué te puedo ayudar?' ni '¿qué te trae por acá?'.\n"
            "• NO hagas preguntas de diagnóstico (Fase 1 o Fase 2).\n"
            "• Responde DIRECTAMENTE a lo que el usuario dijo. Continúa donde quedó la conversación.\n"
            "• Si el usuario mostró interés en productos YA mencionados, EXPLÍCALOS.\n"
            "• Actúa como si estuvieras en MITAD de una conversación, no al inicio.\n\n"
            + system_prompt
        )

    profile = await _load_profile(user_id, pool)
    raw_history = await _load_chat_history(user_id, pool, limit=50)
    chat_history = _filter_chat_history(raw_history)
    pipeline = current_pipeline_state or await _load_pipeline_state(user_id, pool)
    purchases = await _load_purchases(user_id, pool)

    profile_summary = _build_profile_summary(profile)
    pipeline_summary = _build_pipeline_summary(pipeline)
    purchases_summary = _build_purchases_summary(purchases)
    context_msg = USER_CONTEXT_TEMPLATE.format(
        profile_summary=profile_summary,
        purchases_summary=purchases_summary,
        chat_history="(cargando historial...)",
    )
    if pipeline_summary:
        context_msg += f"\n\n## Estado del Pipeline de Ventas\n{pipeline_summary}"

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": context_msg},
    ]

    if is_branding:
        messages.append({
            "role": "system",
            "content": BRANDING_INSTRUCTION + (f"\n\n{extra_instruction}" if extra_instruction else ""),
        })
        messages.append({"role": "user", "content": "inicia la conversación"})
    else:
        await _save_message(user_id, "user", user_message, None, pool, channel)

    messages.extend(chat_history)

    # CRITICAL: The current user message MUST be included in the LLM prompt.
    # Without this, the LLM only sees chat_history (loaded BEFORE this message
    # was saved) and responds to the PREVIOUS turn — causing the agent to be
    # one-turn-behind on every response.
    if not is_branding:
        messages.append({"role": "user", "content": user_message})

    tool_registry = ToolRegistry(pool, mock_api, profile_service, user_id)
    step_count = len([m for m in chat_history if m.get("role") in ("user", "assistant")])

    # -----------------------------------------------------------------------
    # Diagnostic logging
    # -----------------------------------------------------------------------
    user_msg_preview = user_message[:120].replace("\n", "\\n")
    token_est = _estimate_tokens(messages)
    history_roles = [m.get("role", "?") for m in chat_history]
    print(
        f"[react_loop] CONVERSATION_START user_id={user_id} channel={channel} "
        f"step_count={step_count} history_msgs={len(chat_history)} "
        f"history_roles={history_roles} "
        f"est_tokens={token_est} "
        f"pipeline_state={pipeline.get('state')} "
        f"is_branding={is_branding} "
        f"user_msg=\"{user_msg_preview}\""
    )
    # -----------------------------------------------------------------------

    for turn in range(MAX_TURNS):
        # -------------------------------------------------------------------
        # Per-turn diagnostic
        # -------------------------------------------------------------------
        turn_tokens = _estimate_tokens(messages)
        print(
            f"[react_loop] TURN {turn}/{MAX_TURNS} user_id={user_id} "
            f"msg_count={len(messages)} est_tokens={turn_tokens}"
        )
        # -------------------------------------------------------------------
        try:
            response = await llm.complete(messages, tools=TOOLS, tool_choice="auto")
        except Exception as exc:  # noqa: BLE001
            tb = traceback.format_exc()
            print(f"[react_loop] LLM call failed on turn {turn}: {exc}")
            print(f"[react_loop] TRACEBACK:\n{tb}")
            fallback = (
                "Disculpe, estoy teniendo dificultades técnicas. "
                "¿Podría intentarlo de nuevo en un momento?"
            )
            await _save_message(user_id, "assistant", fallback, None, pool, channel)
            return fallback

        choice = response.choices[0]

        if choice.message.tool_calls is None or len(choice.message.tool_calls) == 0:
            content = choice.message.content or ""
            if _is_meta_description(content) and turn < MAX_TURNS - 2:
                print(f"[react_loop] META-DESCRIPTION detected on turn {turn}, content preview: "
                      f"\"{content[:100].replace(chr(10), ' ')}\"")
                print(f"[react_loop] META-DESCRIPTION retrying...")
                messages.append({
                    "role": "user",
                    "content": (
                        "ERROR: Acabas de escribir una descripción de tus acciones en lugar "
                        "de hablarle al usuario. Lee la REGLA CRÍTICA: NUNCA digas 'He enviado' "
                        "ni describas lo que hiciste. AHORA escribe el mensaje REAL que el usuario "
                        "debe recibir, como si estuvieras hablando directamente con él."
                    ),
                })
                continue
            await _save_message(user_id, "assistant", content, None, pool, channel)
            await _log_pipeline(user_id, pool, pipeline, step_count, content)
            print(
                f"[react_loop] FINAL_RESPONSE user_id={user_id} turn={turn} "
                f"content_len={len(content)} preview=\"{content[:150].replace(chr(10), ' ')}\""
            )
            return content

        assistant_msg: dict[str, Any] = {
            "role": "assistant",
            "content": choice.message.content or "",
        }
        if choice.message.tool_calls:
            assistant_msg["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in choice.message.tool_calls
            ]
        messages.append(assistant_msg)

        await _save_message(
            user_id, "assistant",
            choice.message.content or "",
            {"tool_calls": assistant_msg.get("tool_calls")},
            pool, channel,
        )

        for tc in choice.message.tool_calls:
            args = json.loads(tc.function.arguments)
            result = await tool_registry.execute(tc.function.name, args)

            if tc.function.name == "log_user_conversion_status":
                new_state = "won" if args.get("status") == "bought" else "declined"
                await _log_pipeline(
                    user_id, pool, pipeline, step_count + 1,
                    f"Decisión: {args.get('status')} para {args.get('insurance_id')}",
                    state=new_state, metadata={"insurance_id": args.get("insurance_id")},
                )

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": result,
            })
            await _save_message(
                user_id, "tool", result,
                {"tool_call_id": tc.id, "tool_name": tc.function.name},
                pool, channel,
            )

    fallback = (
        "Disculpe, he necesitado varios pasos para procesar su solicitud. "
        "¿Podría resumirme qué es lo que más le interesa sobre nuestros seguros?"
    )
    await _save_message(user_id, "assistant", fallback, None, pool, channel)
    await _log_pipeline(user_id, pool, pipeline, step_count, "Max turns reached")
    return fallback


async def _load_purchases(user_id: str, pool: asyncpg.Pool) -> list[dict[str, Any]]:
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT insurance_id, status, created_at FROM conversions "
            "WHERE user_id = $1 AND status = 'bought' ORDER BY created_at DESC",
            user_id,
        )
    return [dict(r) for r in rows]


def _build_purchases_summary(purchases: list[dict[str, Any]]) -> str:
    if not purchases:
        return "Sin compras previas. El usuario es un prospecto nuevo — MODO VENDEDOR."
    lines = [f"El usuario YA compró {len(purchases)} seguro(s):"]
    for p in purchases:
        lines.append(f"- {p['insurance_id']} ({p['created_at']})")
    lines.append("MODO SOPORTE: Ayuda con dudas de sus pólizas. Usa generate_verification_link si necesita ver identidad.")
    return "\n".join(lines)


async def _load_pipeline_state(user_id: str, pool: asyncpg.Pool) -> dict:
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT state, step, reason, metadata, created_at "
            "FROM conversation_pipeline WHERE user_id = $1 "
            "ORDER BY created_at DESC LIMIT 1",
            user_id,
        )
    if row is None or "state" not in (dict(row) if row else {}):
        return {"state": "new", "step": 0, "reason": "", "metadata": {}}
    meta = row.get("metadata") or {}
    if isinstance(meta, str):
        meta = json.loads(meta)
    return {
        "state": row.get("state") or "new",
        "step": row.get("step") or 0,
        "reason": row.get("reason") or "",
        "metadata": meta or {},
        "updated_at": str(row["created_at"]) if row.get("created_at") else "",
    }


def _build_pipeline_summary(pipeline: dict) -> str:
    if not pipeline or pipeline.get("state") == "new":
        return ""
    state = pipeline["state"]
    labels = {
        "discovery": "Descubriendo necesidades del cliente",
        "recommending": "Presentando recomendaciones de seguros",
        "negotiating": "Manejando objeciones y preguntas",
        "closing": "Cerrando la venta",
        "won": "Venta concretada",
        "declined": "Cliente rechazó la oferta",
        "abandoned": "Conversación abandonada (sin respuesta)",
        "follow_up": "Requiere seguimiento",
    }
    label = labels.get(state, state)
    text = f"Estado actual: **{label}** (paso {pipeline.get('step', 0)})"
    if pipeline.get("reason"):
        text += f"\nÚltimo evento: {pipeline['reason']}"
    # When the conversation has already progressed past the initial greeting
    # and discovery phases, add an explicit instruction to prevent the LLM
    # from re-introducing itself or re-asking diagnosis questions.
    if state not in ("new", "discovery"):
        text += (
            "\n\n⚠️ CRÍTICO: La conversación YA está avanzada. "
            "NO te presentes de nuevo ('Soy David, asesor de...'). "
            "NO preguntes '¿en qué te puedo ayudar?' ni '¿qué te trae por acá?'. "
            "Responde directamente a lo que el usuario dijo, continúa la conversación "
            "donde quedó, y avanza hacia la recomendación o el cierre."
        )
    return text


async def _log_pipeline(
    user_id: str,
    pool: asyncpg.Pool,
    current: dict,
    step: int,
    reason: str,
    state: str | None = None,
    metadata: dict | None = None,
) -> None:
    new_state = state or _infer_state(step, reason, current.get("state", "new"))
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO conversation_pipeline (user_id, state, step, reason, metadata) "
            "VALUES ($1, $2, $3, $4, $5)",
            user_id, new_state, step, reason, json.dumps(metadata or {}),
        )


def _infer_state(step: int, reason: str, current_state: str) -> str:
    if "won" in current_state or "declined" in current_state or "abandoned" in current_state:
        return current_state
    if step <= 2:
        return "discovery"
    if step <= 4:
        return "recommending"
    if step <= 6:
        return "negotiating"
    return "closing"
