from collections.abc import Callable
from typing import Any

import asyncpg

from src.agent.tools.catalog_tool import fetch_insurance_catalog
from src.agent.tools.conversion_tool import log_user_conversion_status
from src.agent.tools.profile_tool import extract_and_update_profile
from src.agent.tools.recommendation_tool import get_recommendation_triangulation
from src.mock_api.client import MockAPIClient
from src.services.profile_service import ProfileService

ToolHandler = Callable[..., Any]


class ToolRegistry:
    def __init__(
        self,
        pool: asyncpg.Pool,
        mock_api: MockAPIClient,
        profile_service: ProfileService,
        user_id: str,
    ) -> None:
        self._pool = pool
        self._mock_api = mock_api
        self._profile_service = profile_service
        self._user_id = user_id
        self._handlers: dict[str, ToolHandler] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        self._handlers["fetch_insurance_catalog"] = self._handle_catalog
        self._handlers["get_recommendation_triangulation"] = self._handle_recommendation
        self._handlers["log_user_conversion_status"] = self._handle_conversion
        self._handlers["extract_and_update_profile"] = self._handle_profile
        self._handlers["request_human_help"] = self._handle_human_help
        self._handlers["generate_verification_link"] = self._handle_verification_link
        self._handlers["generate_payment_link"] = self._handle_payment_link
        self._handlers["generate_catalog_link"] = self._handle_catalog_link
        self._handlers["check_user_purchases"] = self._handle_check_purchases

    async def execute(self, tool_name: str, arguments: dict[str, Any]) -> str:
        handler = self._handlers.get(tool_name)
        if handler is None:
            return f"Error: herramienta desconocida '{tool_name}'"
        return await handler(**arguments)

    async def _handle_catalog(self, query: str | None = None) -> str:
        return await fetch_insurance_catalog(query, self._mock_api)

    async def _handle_recommendation(self) -> str:
        return await get_recommendation_triangulation(
            self._user_id, self._pool, self._mock_api
        )

    async def _handle_conversion(self, insurance_id: str, status: str) -> str:
        return await log_user_conversion_status(
            self._user_id, insurance_id, status, self._pool, self._mock_api
        )

    async def _handle_profile(self, message: str) -> str:
        return await extract_and_update_profile(
            self._user_id, message, self._pool, self._profile_service
        )

    async def _handle_human_help(self, question: str, context: str = "") -> str:
        async with self._pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO agent_questions (user_id, conversation_message, question, status) "
                "VALUES ($1, $2, $3, 'pending')",
                self._user_id, context, question,
            )
            await conn.execute(
                "INSERT INTO conversation_pipeline (user_id, state, step, reason) "
                "VALUES ($1, 'paused', 0, $2)",
                self._user_id, f"Necesita info: {question[:100]}",
            )
        return (
            "Déjame consultar eso un momento, ya te confirmo."
        )

    async def _handle_verification_link(self) -> str:
        import secrets
        token = secrets.token_urlsafe(24)
        async with self._pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO verification_tokens (user_id, token) VALUES ($1, $2)",
                self._user_id, token,
            )
        from src.config import config
        url = f"{config.agent_url}/verify/{token}"
        return (
            f"Enlace de verificación (USA ESTE URL EXACTO, no lo cambies): {url}\n"
            "Envía este enlace al usuario para que verifique su identidad. "
            "Cuando el usuario complete la verificación, recibirás una notificación automática."
        )

    async def _handle_payment_link(self, insurance_id: str, amount_cop: int = 0) -> str:
        import secrets
        product = self._mock_api.get_product_by_id(insurance_id)
        if amount_cop == 0:
            if product and product.get("planes"):
                amount_cop = product["planes"][0]["precio_fijo"]

        token = secrets.token_urlsafe(24)
        async with self._pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO payment_tokens (user_id, token, insurance_id, amount_cop) "
                "VALUES ($1, $2, $3, $4)",
                self._user_id, token, insurance_id, amount_cop,
            )
        from src.config import config

        url = f"{config.agent_url}/pay/{token}"
        product_name = (product.get("nombre", insurance_id) if product else insurance_id) if amount_cop else insurance_id
        return (
            f"Enlace de pago (USA ESTE URL EXACTO, no lo cambies): {url}\n"
            f"Seguro: {product_name} — ${amount_cop:,} COP\n"
            "Envía este enlace al usuario para que complete el pago. "
            "Cuando el pago se complete, el sistema lo confirmará automáticamente."
        )

    async def _handle_catalog_link(self, plan_ids: str) -> str:
        from src.config import config
        url = f"{config.agent_url}/dashboard/tools/catalog?plans={plan_ids}&user_id={self._user_id}"
        return (
            f"Enlace al catálogo (USA ESTE URL EXACTO, no lo cambies): {url}\n"
            f"Planes seleccionados: {plan_ids}\n"
            "Envía este enlace al usuario para que pueda ver y comparar los planes recomendados."
        )

    async def _handle_check_purchases(self) -> str:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT insurance_id, status, created_at FROM conversions "
                "WHERE user_id = $1 AND status = 'bought' ORDER BY created_at DESC",
                self._user_id,
            )
        if not rows:
            return "El usuario no ha comprado ningún seguro aún. Debes operar en MODO VENDEDOR y ofrecer seguros."
        lines = ["El usuario YA compró los siguientes seguros:"]
        for r in rows:
            lines.append(f"- {r['insurance_id']} (comprado el {r['created_at']})")
        lines.append("Opera en MODO SOPORTE: ayuda con dudas sobre sus pólizas, reclamos, o cambios.")
        lines.append("Si necesita información sensible sobre su póliza, usa generate_verification_link para verificar identidad.")
        return "\n".join(lines)
