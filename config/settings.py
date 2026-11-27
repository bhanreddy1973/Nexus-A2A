"""Application settings loaded from environment variables.

Why this file exists
--------------------
A2A servers, clients, and (later) LLM calls all need the same host, port,
and NVIDIA NIM configuration. Centralizing that here means:

1. No hardcoded secrets or URLs in agent/server code.
2. One place to change defaults for local vs Docker later.
3. Validation fails fast if someone sets a non-NVIDIA model.

Day 1 note: the Hello World agent does not call LiteLLM yet. These LLM
fields are prepared so we can plug NVIDIA NIM in without touching the
A2A transport layer.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed NEXUS settings (NVIDIA NIM only for LLM access)."""

    model_config = SettingsConfigDict(
        # Load from .env if present; process env vars always win.
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- A2A HTTP server ---
    nexus_host: str = Field(default="127.0.0.1", description="Bind host")
    nexus_port: int = Field(
        default=9999,
        ge=1,
        le=65535,
        description="Bind port (9999 avoids common FastAPI use of 8000)",
    )
    nexus_agent_url: str = Field(
        default="http://127.0.0.1:9999",
        description="Public URL advertised in the Agent Card",
    )
    nexus_log_level: str = Field(default="INFO", description="Logging level")

    # --- LLM: NVIDIA NIM only (via LiteLLM) ---
    llm_provider: str = Field(
        default="nvidia_nim",
        description="Must be nvidia_nim — NEXUS does not use other providers",
    )
    llm_model: str = Field(
        default="nvidia_nim/meta/llama-3.1-8b-instruct",
        description="LiteLLM model id; must start with nvidia_nim/",
    )
    llm_api_key: str = Field(
        default="",
        description="NVIDIA API key (nvapi-...). Empty is OK for Day 1 tests.",
    )
    llm_api_base: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        description="NVIDIA NIM OpenAI-compatible base URL",
    )

    @field_validator("llm_provider")
    @classmethod
    def provider_must_be_nvidia(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized != "nvidia_nim":
            raise ValueError(
                f"NEXUS allows only llm_provider='nvidia_nim', got {value!r}"
            )
        return normalized

    @field_validator("llm_model")
    @classmethod
    def model_must_be_nvidia_nim(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized.startswith("nvidia_nim/"):
            raise ValueError(
                "NEXUS allows only NVIDIA NIM models via LiteLLM. "
                f"Expected llm_model starting with 'nvidia_nim/', got {value!r}"
            )
        return normalized

    @field_validator("nexus_log_level")
    @classmethod
    def normalize_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if level not in allowed:
            raise ValueError(f"Invalid NEXUS_LOG_LEVEL={value!r}; use one of {allowed}")
        return level

    @property
    def agent_listen_url(self) -> str:
        """Convenience URL built from bind host/port (may differ from card URL)."""
        return f"http://{self.nexus_host}:{self.nexus_port}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a process-wide Settings singleton.

    Why cache?
    - Reading/parsing env on every import is wasteful.
    - Agents and the client should see one consistent snapshot.
    - Call get_settings.cache_clear() in tests if you change env mid-process.
    """
    return Settings()
