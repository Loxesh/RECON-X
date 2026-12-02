
"""Tenant-owned LLM budget policy document."""

from decimal import Decimal

from pydantic import Field, field_validator

from app.models.base import TenantDocument


class LLMBudgetDocument(TenantDocument):
    """Organisation-wide or job-specific LLM budget policy."""

    job_id: str | None = Field(default=None, min_length=1, max_length=128)
    budget_limit: Decimal = Field(gt=Decimal("0"))
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    alert_threshold: Decimal = Field(
        default=Decimal("0.80"),
        gt=Decimal("0"),
        le=Decimal("1"),
    )
    enabled: bool = True

    @field_validator("budget_limit", "alert_threshold")
    @classmethod
    def reject_float_values(cls, value: Decimal) -> Decimal:
        if not isinstance(value, Decimal):
            raise TypeError("Budget values must use Decimal.")
        return value
