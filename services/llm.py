"""LLM service abstraction (NVIDIA NIM via LiteLLM).

Layering for NEXUS
------------------
1. A2A protocol layer  → server / AgentExecutor / client
2. Agent business logic → agents/*/agent.py
3. LLM service         → this module (optional dependency of agents)
4. Configuration       → config/settings.py

Day 1: Hello World uses ``NullLLMService`` / no LLM call.
Later: inject ``NvidiaNimLiteLLMService`` without changing A2A transport.
"""

from __future__ import annotations

import logging
from typing import Protocol, runtime_checkable

from config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


@runtime_checkable
class LLMService(Protocol):
    """Minimal async completion interface for agent business logic."""

    async def complete(self, prompt: str) -> str:
        """Return model text for ``prompt``."""


class NullLLMService:
    """Placeholder used when no credentials / Day 1 deterministic agents."""

    async def complete(self, prompt: str) -> str:
        raise RuntimeError(
            "NullLLMService cannot call a model. "
            "Use NvidiaNimLiteLLMService when LLM_API_KEY is configured."
        )


class NvidiaNimLiteLLMService:
    """LiteLLM client locked to NVIDIA NIM models.

    Not used by the Day 1 Hello World acceptance path. Kept ready so later
    agents can depend on ``LLMService`` without importing LiteLLM everywhere.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if self.settings.llm_provider != "nvidia_nim":
            raise ValueError("NEXUS only supports llm_provider='nvidia_nim'")
        if not self.settings.llm_model.startswith("nvidia_nim/"):
            raise ValueError("llm_model must start with 'nvidia_nim/'")

    async def complete(self, prompt: str) -> str:
        if not self.settings.llm_api_key:
            raise RuntimeError(
                "LLM_API_KEY is empty. Set a NVIDIA NIM key (nvapi-...) to call the model."
            )

        # Import lazily so Day 1 tests do not require a working NIM session.
        from litellm import acompletion

        logger.info(
            "LiteLLM NVIDIA NIM request model=%s prompt_chars=%d",
            self.settings.llm_model,
            len(prompt),
        )
        response = await acompletion(
            model=self.settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            api_key=self.settings.llm_api_key,
            api_base=self.settings.llm_api_base or None,
        )
        content = response.choices[0].message.content
        return content or ""


def build_llm_service(settings: Settings | None = None) -> LLMService:
    """Factory: NIM service when a key exists, otherwise NullLLMService."""
    cfg = settings or get_settings()
    if cfg.llm_api_key.strip():
        return NvidiaNimLiteLLMService(cfg)
    return NullLLMService()
