"""NEXUS configuration package.

Exports the shared Settings object so agents and clients load the same
host/port/LLM policy from environment variables.
"""

from config.settings import Settings, get_settings

__all__ = ["Settings", "get_settings"]
