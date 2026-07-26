import argparse
import asyncio
from contextlib import asynccontextmanager

from src.config import config
from src.db.connection import close_pool, create_pool, init_db
from src.llm.client import LLMClient
from src.mock_api.client import MockAPIClient


async def _run_terminal() -> None:
    from src.adapters.terminal import run_terminal_loop

    pool = await create_pool()
    await init_db(pool)
    try:
        await run_terminal_loop(pool)
    finally:
        await close_pool()


async def _run_http(host: str, port: int) -> None:
    import uvicorn
    from fastapi import FastAPI

    from src.adapters.http_adapter import create_router

    pool = await create_pool()
    await init_db(pool)

    llm = LLMClient()
    mock_api = MockAPIClient()

    from src.services.chat_service import ChatService
    svc = ChatService(pool, llm, mock_api)
    await svc.process_unanswered_on_startup()

    router = create_router(llm, mock_api)

    from src.adapters.debug_dashboard import (
        create_debug_api_router,
        create_debug_router,
    )
    from src.adapters.homepage import create_homepage_router
    from src.adapters.public_pages import create_public_router

    @asynccontextmanager
    async def lifespan(a: FastAPI):
        yield
        await close_pool()

    app_obj = FastAPI(title="David - Colsubsidio Insurance Agent", lifespan=lifespan)
    app_obj.include_router(create_homepage_router())
    app_obj.include_router(router)
    app_obj.include_router(create_debug_router())
    app_obj.include_router(create_debug_api_router())
    app_obj.include_router(create_public_router())

    config_obj = uvicorn.Config(app_obj, host=host, port=port, log_level="info")
    server = uvicorn.Server(config_obj)
    await server.serve()


def main() -> None:
    parser = argparse.ArgumentParser(description="David - Colsubsidio Insurance Agent")
    parser.add_argument(
        "--mode",
        choices=["terminal", "http"],
        default="terminal",
        help="Modo de ejecución (default: terminal)",
    )
    parser.add_argument("--host", default="0.0.0.0", help="Host para modo HTTP")
    parser.add_argument("--port", type=int, default=8000, help="Puerto para modo HTTP")
    args = parser.parse_args()

    print(f"LLM Model: {config.llm_model}")
    print(f"LLM Base URL: {config.llm_base_url}")
    print(f"DB URL: {config.database_url}")
    print(f"Mode: {args.mode}")

    if args.mode == "terminal":
        asyncio.run(_run_terminal())
    else:
        asyncio.run(_run_http(args.host, args.port))


if __name__ == "__main__":
    main()
