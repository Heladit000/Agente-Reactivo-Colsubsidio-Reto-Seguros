import asyncio
import sys

import asyncpg

from src.llm.client import LLMClient
from src.mock_api.client import MockAPIClient
from src.services.chat_service import ChatService


async def _async_input(prompt: str) -> str:
    sys.stdout.write(prompt)
    sys.stdout.flush()
    loop = asyncio.get_event_loop()
    return (await loop.run_in_executor(None, sys.stdin.readline)).rstrip("\n")


def _print_david(text: str) -> None:
    sys.stdout.write(f"\n[David]: {text}\n")
    sys.stdout.flush()


async def _welcome(chat_service: ChatService) -> str:
    _print_david(
        "¡Hola! Soy David, asesor de seguros de Colsubsidio. "
        "Estoy aquí para ayudarle a encontrar el seguro que mejor se adapte a sus necesidades.\n"
    )

    while True:
        raw = (await _async_input(
            "Ingrese su número de teléfono, email o ID de usuario ('nuevo' para crear uno): "
        )).strip()
        if raw.lower() == "nuevo":
            user_id = await chat_service.create_user()
            _print_david(f"He creado un nuevo perfil para usted. Su ID es: {user_id}")
            return user_id
        if raw:
            try:
                user_id = await chat_service.get_or_create_user(raw)
                return user_id
            except Exception:  # noqa: BLE001
                _print_david("No pude encontrar ese usuario. Intente nuevamente o escriba 'nuevo'.")
                continue


async def run_terminal_loop(pool: asyncpg.Pool) -> None:
    llm = LLMClient()
    mock_api = MockAPIClient()
    chat_service = ChatService(pool, llm, mock_api)

    user_id = await _welcome(chat_service)
    profile = await chat_service.get_profile(user_id)
    if profile.get("binnacle") and len(profile["binnacle"]) > 0:
        _print_david("Ya tengo algo de información sobre usted. ¡Continuemos!")

    _print_david("¿En qué puedo ayudarle hoy? (Escriba 'salir' para terminar)")

    while True:
        line = (await _async_input("\nTú: ")).strip()
        if line.lower() in ("salir", "exit", "quit"):
            _print_david(
                "¡Gracias por conversar conmigo! Si necesita algo más, aquí estaré. "
                "¡Que tenga un excelente día!"
            )
            break
        if not line:
            continue

        try:
            response = await chat_service.process_message(user_id, line)
            _print_david(response)
        except Exception as e:  # noqa: BLE001
            _print_david(f"Disculpe, ocurrió un error. ¿Podría intentarlo de nuevo? ({e})")
