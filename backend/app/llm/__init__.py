
"""LLM package exports.

LLMGateway is loaded lazily to avoid circular imports between
the LLM gateway and cost-management modules.
"""

from app.llm.schemas import (
    LLMMessage,
    LLMRequest,
    LLMResponse,
    LLMUsageContext,
)

__all__ = [
    "LLMGateway",
    "LLMMessage",
    "LLMRequest",
    "LLMResponse",
    "LLMUsageContext",
]


def __getattr__(name: str):
    """Load gateway only when explicitly requested."""
    if name == "LLMGateway":
        from app.llm.gateway import LLMGateway

        return LLMGateway

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
