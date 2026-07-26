import asyncio
from typing import Any

from openai import AsyncOpenAI

from src.config import config


class LLMClient:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            api_key=config.llm_api_key,
            base_url=config.llm_base_url,
        )
        self._model = config.llm_model
        self._semaphore = asyncio.Semaphore(config.llm_max_concurrency)

    async def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
    ) -> Any:
        async with self._semaphore:
            kwargs: dict[str, Any] = {
                "model": self._model,
                "messages": messages,
                "temperature": 0.7,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice
            return await self._client.chat.completions.create(**kwargs)


llm_client = LLMClient()
