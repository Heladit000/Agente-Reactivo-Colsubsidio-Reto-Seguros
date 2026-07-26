import json
import re
from datetime import UTC, datetime

import asyncpg

from src.agent.react_loop import _build_profile_summary, _save_message, run_agent_loop
from src.config import config
from src.llm.client import LLMClient
from src.llm.prompts import CHANNEL_GREETING_PROMPTS
from src.mock_api.client import MockAPIClient
from src.services.profile_service import ProfileService

PIPELINE_STATES = ["new", "discovery", "recommending", "negotiating", "closing",
                   "won", "declined", "abandoned", "follow_up"]


def _normalize_phone(raw: str | None) -> str | None:
    """Strip all non-digit chars. Returns None if the result is empty."""
    if raw is None:
        return None
    digits = re.sub(r"\D", "", raw)
    return digits if digits else None


class ChatService:
    def __init__(
        self,
        pool: asyncpg.Pool,
        llm: LLMClient,
        mock_api: MockAPIClient,
    ) -> None:
        self._pool = pool
        self._llm = llm
        self._mock_api = mock_api
        self._profile_service = ProfileService(llm)

    async def get_or_create_user(
        self, identifier: str, channel: str = "terminal", name: str | None = None
    ) -> str:
        # Normalize phone numbers so "+57 324 3689272" and "573243689272" match
        is_phone = channel != "email" and not ("@" in (identifier or ""))
        lookup_phone = _normalize_phone(identifier) if is_phone else None
        lookup_email = identifier if channel == "email" or "@" in (identifier or "") else None

        async with self._pool.acquire() as conn:
            if lookup_phone:
                row = await conn.fetchrow(
                    "SELECT id, phone_number, email, name FROM users "
                    "WHERE phone_number = $1",
                    lookup_phone,
                )
                if row is not None:
                    await self._update_last_active(str(row["id"]))
                    if name and not row["name"]:
                        await conn.execute(
                            "UPDATE users SET name = $1 WHERE id = $2",
                            name, str(row["id"]),
                        )
                    return str(row["id"])

                # If the phone looks like a WhatsApp internal ID (15+ digits)
                # and a name is provided, try to find a user by name as fallback.
                # WhatsApp may use a different internal ID than the phone number
                # used during branding — this prevents duplicate users.
                if lookup_phone and len(lookup_phone) > 15 and name:
                    # Use partial name matching: "Nicolas.P" should match "Nicolas Prieto"
                    name_row = await conn.fetchrow(
                        "SELECT id, phone_number, email, name FROM users "
                        "WHERE (name ILIKE '%' || $1 || '%' "
                        "   OR $1 ILIKE '%' || name || '%') "
                        "AND phone_number IS NOT NULL "
                        "AND length(phone_number) <= 15 "
                        "ORDER BY last_active_at DESC LIMIT 1",
                        name,
                    )
                    if name_row is not None:
                        # Merge: this internal WhatsApp ID belongs to an
                        # existing branded user — return the existing user.
                        print(
                            f"[chat_service] WhatsApp internal ID {lookup_phone} "
                            f"matched existing user '{name_row['name']}' "
                            f"(id={str(name_row['id'])}) via name '{name}'"
                        )
                        await self._update_last_active(str(name_row["id"]))
                        return str(name_row["id"])

            if lookup_email:
                row = await conn.fetchrow(
                    "SELECT id, phone_number, email, name FROM users "
                    "WHERE email = $1",
                    lookup_email,
                )
                if row is not None:
                    await self._update_last_active(str(row["id"]))
                    if name and not row["name"]:
                        await conn.execute(
                            "UPDATE users SET name = $1 WHERE id = $2",
                            name, str(row["id"]),
                        )
                    # Merge phone if we have it and the existing user doesn't
                    if lookup_phone and not row["phone_number"]:
                        await conn.execute(
                            "UPDATE users SET phone_number = $1 WHERE id = $2",
                            lookup_phone, str(row["id"]),
                        )
                    return str(row["id"])

            # Create new user — store normalized phone, original email
            cols: list[str] = []
            vals: list[str] = []
            if lookup_phone:
                cols.append("phone_number")
                vals.append(lookup_phone)
            elif lookup_email:
                cols.append("email")
                vals.append(lookup_email)
            if name:
                cols.append("name")
                vals.append(name)
            placeholders = ", ".join(f"${i+1}" for i in range(len(cols)))
            row = await conn.fetchrow(
                f"INSERT INTO users ({', '.join(cols)}) VALUES ({placeholders}) RETURNING id",
                *vals,
            )
            await self._ensure_profile(conn, str(row["id"]))
            return str(row["id"])

    async def find_or_create_branding_user(
        self, phone: str | None, email: str | None, name: str | None
    ) -> tuple[str, bool]:
        norm_phone = _normalize_phone(phone)
        async with self._pool.acquire() as conn:
            if norm_phone:
                row = await conn.fetchrow(
                    "SELECT id FROM users WHERE phone_number = $1", norm_phone
                )
                if row:
                    await self._merge_identifiers(conn, str(row["id"]), norm_phone, email, name)
                    stale = await self._check_stale(str(row["id"]))
                    await self._update_last_active(str(row["id"]))
                    return str(row["id"]), stale

            if email:
                row = await conn.fetchrow(
                    "SELECT id FROM users WHERE email = $1", email
                )
                if row:
                    await self._merge_identifiers(conn, str(row["id"]), norm_phone, email, name)
                    stale = await self._check_stale(str(row["id"]))
                    await self._update_last_active(str(row["id"]))
                    return str(row["id"]), stale

            row = await conn.fetchrow(
                "INSERT INTO users (phone_number, email, name) VALUES ($1, $2, $3) RETURNING id",
                norm_phone, email, name,
            )
            await self._ensure_profile(conn, str(row["id"]))
            return str(row["id"]), False

    async def _merge_identifiers(
        self,
        conn: asyncpg.Connection,
        user_id: str,
        phone: str | None,
        email: str | None,
        name: str | None,
    ) -> None:
        updates: list[str] = []
        args: list[str] = []
        idx = 1
        for col, val in [("phone_number", phone), ("email", email), ("name", name)]:
            if val:
                updates.append(f"{col} = COALESCE(users.{col}, ${idx})")
                args.append(val)
                idx += 1
        if updates:
            args.append(user_id)
            await conn.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE id = ${idx}",
                *args,
            )

    async def _check_stale(self, user_id: str) -> bool:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT last_active_at FROM users WHERE id = $1", user_id
            )
            if row is None:
                return False
            last = row["last_active_at"]
            if last is None:
                return False
            delta = datetime.now(UTC) - last.replace(tzinfo=UTC)
            return delta.days >= config.stale_conversation_days

    async def _update_last_active(self, user_id: str) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET last_active_at = NOW(), updated_at = NOW() WHERE id = $1",
                user_id,
            )

    async def _ensure_profile(self, conn: asyncpg.Connection, user_id: str) -> None:
        await conn.execute(
            "INSERT INTO user_profiles (user_id, profile, binnacle) VALUES ($1, '{}', '[]') "
            "ON CONFLICT (user_id) DO NOTHING",
            user_id,
        )

    async def create_user(self) -> str:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "INSERT INTO users (phone_number) VALUES (NULL) RETURNING id"
            )
            await self._ensure_profile(conn, str(row["id"]))
            return str(row["id"])

    async def process_message(
        self, user_id: str, content: str, channel: str = "terminal"
    ) -> str:
        await self._update_last_active(user_id)
        await self._profile_service.extract_and_update(user_id, content, self._pool)

        pipeline = await self.get_pipeline_state(user_id)

        try:
            response = await run_agent_loop(
                user_id=user_id,
                pool=self._pool,
                mock_api=self._mock_api,
                llm=self._llm,
                user_message=content,
                profile_service=self._profile_service,
                channel=channel,
                current_pipeline_state=pipeline,
            )
            return response
        except Exception as e:  # noqa: BLE001
            import traceback
            print(f"[chat_service] process_message FAILED user={user_id}: {e}")
            traceback.print_exc()
            # Don't re-raise — return a fallback so the caller gets a response
            return (
                "Disculpa, tuve un problema técnico procesando tu mensaje. "
                "¿Podrías intentarlo de nuevo?"
            )

    async def start_branding_conversation(
        self, channel: str, profile_text: str, name: str | None,
        phone: str | None, email: str | None,
    ) -> dict:
        print(f"[branding] find_or_create_branding_user phone={phone} email={email}...")
        user_id, is_stale = await self.find_or_create_branding_user(phone, email, name)
        print(f"[branding] user_id={user_id} is_stale={is_stale}")

        print("[branding] seeding profile from paragraph...")
        try:
            await self._profile_service.seed_from_paragraph(
                user_id, profile_text, name, self._pool
            )
            print("[branding] seed_from_paragraph OK")
        except Exception as e:  # noqa: BLE001
            print(f"[branding] seed_from_paragraph FAILED (non-fatal): {e}")

        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT profile FROM user_profiles WHERE user_id = $1", user_id
            )
        profile = {}
        if row is not None:
            profile = json.loads(row["profile"]) if isinstance(row["profile"], str) else row["profile"]
        profile_summary = _build_profile_summary(profile)

        print("[branding] getting triangulation recommendations...")
        recommendations = await self._mock_api.get_recommendations(profile, top_n=3)
        rec_text = "Sin recomendaciones específicas."
        if recommendations:
            rec_lines = []
            for i, rec in enumerate(recommendations, 1):
                product = self._mock_api.get_product_by_id(rec["insurance_id"])
                if product and product.get("planes"):
                    price = product["planes"][0]["precio_fijo"]
                    name = product.get("nombre", rec["insurance_id"])
                    price_str = f"${price:,} COP/mes"
                else:
                    name = rec["insurance_id"]
                    price_str = "precio no disponible"
                hook = rec.get("hook", "")
                rec_lines.append(
                    f"{i}. **{name}** — {price_str}\n"
                    f"   {hook}"
                )
            rec_text = "\n".join(rec_lines)
        print(f"[branding] recommendations: {rec_text[:200]}...")

        greeting_prompt = CHANNEL_GREETING_PROMPTS.get(
            channel, CHANNEL_GREETING_PROMPTS["whatsapp"]
        )
        prompt_text = greeting_prompt.format(
            profile_summary=profile_summary,
            recommendations=rec_text,
        )

        stale_note = ""
        if is_stale:
            stale_note = (
                f" Han pasado más de {config.stale_conversation_days} días desde el último contacto. "
                "Preséntate nuevamente, NO asumas que recuerda la conversación anterior."
            )
            prompt_text += f"\n\nNOTA ADICIONAL: {stale_note}"

        print("[branding] generating greeting via LLM...")
        try:
            response = await self._llm.complete(
                messages=[
                    {"role": "system", "content": prompt_text},
                    {"role": "user", "content": "Escribe ahora tu mensaje:"},
                ],
                tools=None,
            )
            message = response.choices[0].message.content or ""
            print(f"[branding] LLM returned {len(message)} chars")
        except Exception as e:  # noqa: BLE001
            print(f"[branding] LLM generation FAILED: {e}")
            message = (
                f"¡Hola{f' {name}' if name else ''}! Soy David de Colsubsidio. "
                "Quería presentarte nuestros seguros. ¿Te interesaría conocer más? "
                "Estoy aquí para ayudarte."
            )

        await _save_message(user_id, "assistant", message, None, self._pool, channel)

        # The branding message already mentions specific products and prices —
        # this conversation is past discovery and into recommending.
        async with self._pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO conversation_pipeline (user_id, state, step, reason) "
                "VALUES ($1, 'recommending', 2, 'Campaña de marketing con recomendaciones iniciales')",
                user_id,
            )

        print(f"[branding] OK user_id={user_id} msg_len={len(message)}")
        return {
            "user_id": user_id,
            "message": message,
            "is_returning_user": is_stale,
        }

    async def get_profile(self, user_id: str) -> dict:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT profile, binnacle, updated_at FROM user_profiles WHERE user_id = $1",
                user_id,
            )
            if row is None:
                return {"profile": {}, "binnacle": [], "updated_at": None}
            return {
                "profile": json.loads(row["profile"]) if isinstance(row["profile"], str) else row["profile"],
                "binnacle": json.loads(row["binnacle"]) if isinstance(row["binnacle"], str) else row["binnacle"],
                "updated_at": str(row["updated_at"]) if row["updated_at"] else None,
            }

    async def get_conversions(self, user_id: str) -> list[dict]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT insurance_id, status, created_at FROM conversions WHERE user_id = $1 ORDER BY created_at DESC",
                user_id,
            )
            return [
                {"insurance_id": r["insurance_id"], "status": r["status"], "created_at": str(r["created_at"])}
                for r in rows
            ]

    async def log_pipeline_event(
        self, user_id: str, state: str, step: int = 0, reason: str = "", metadata: dict | None = None
    ) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO conversation_pipeline (user_id, state, step, reason, metadata) "
                "VALUES ($1, $2, $3, $4, $5)",
                user_id, state, step, reason, json.dumps(metadata or {}),
            )

    async def get_pipeline_state(self, user_id: str) -> dict:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT state, step, reason, metadata, created_at "
                "FROM conversation_pipeline WHERE user_id = $1 "
                "ORDER BY created_at DESC LIMIT 1",
                user_id,
            )
            if row is None:
                return {"state": "new", "step": 0, "reason": "", "metadata": {}}
            return {
                "state": row["state"],
                "step": row["step"],
                "reason": row["reason"] or "",
                "metadata": json.loads(row["metadata"]) if isinstance(row["metadata"], str) else (row["metadata"] or {}),
                "updated_at": str(row["created_at"]),
            }

    async def _count_recent_failures(self, user_id: str) -> int:
        """Count consecutive user messages without assistant reply."""
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT COUNT(*) as cnt FROM chat_messages cm
                WHERE cm.user_id = $1 AND cm.role = 'user'
                  AND NOT EXISTS (
                    SELECT 1 FROM chat_messages cm2
                    WHERE cm2.user_id = cm.user_id
                      AND cm2.role = 'assistant'
                      AND cm2.created_at > cm.created_at
                  )
            """, user_id)
            return row["cnt"] if row else 0

    async def get_unanswered_users(self) -> list[dict]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT DISTINCT ON (cm.user_id) cm.user_id, cm.content, cm.channel, cm.created_at
                FROM chat_messages cm
                WHERE cm.role = 'user'
                  AND NOT EXISTS (
                    SELECT 1 FROM chat_messages cm2
                    WHERE cm2.user_id = cm.user_id
                      AND cm2.role = 'assistant'
                      AND cm2.created_at > cm.created_at
                  )
                ORDER BY cm.user_id, cm.created_at DESC
                LIMIT 50
            """)
            return [
                {"user_id": str(r["user_id"]), "last_message": r["content"],
                 "channel": r["channel"] or "terminal", "created_at": str(r["created_at"])}
                for r in rows
            ]

    async def process_unanswered_on_startup(self) -> int:
        unanswered = await self.get_unanswered_users()
        count = 0
        failed = 0
        for entry in unanswered:
            # Skip if this user already had 3+ unanswered attempts
            # (circuit breaker — prevents infinite retry loops)
            attempt_count = await self._count_recent_failures(entry["user_id"])
            if attempt_count >= 3:
                print(
                    f"[Startup] Skipping user {entry['user_id']} — "
                    f"{attempt_count} recent failures (circuit breaker)"
                )
                continue
            try:
                await self.process_message(
                    entry["user_id"], entry["last_message"],
                    channel=entry["channel"],
                )
                count += 1
                print(f"[Startup] Replied to pending message for user {entry['user_id']}")
            except Exception as e:  # noqa: BLE001
                failed += 1
                print(f"[Startup] Failed to reply to {entry['user_id']}: {e}")
        if count or failed:
            print(f"[Startup] Processed {count} unanswered, {failed} failed")
        return count
