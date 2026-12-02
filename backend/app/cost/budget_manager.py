
"""Tenant-scoped LLM budget checks and alert events."""

import logging
from dataclasses import dataclass
from decimal import Decimal
from typing import Callable

from bson.decimal128 import Decimal128
from pymongo.collection import Collection

from app.llm.schemas import LLMUsageContext
from app.models.llm_budget import LLMBudgetDocument

logger = logging.getLogger(__name__)


class BudgetExceededError(RuntimeError):
    """Raised when an optional LLM call must not proceed."""


@dataclass(frozen=True)
class BudgetPolicy:
    org_id: str
    limit: Decimal
    currency: str = "USD"
    job_id: str | None = None
    alert_threshold: Decimal = Decimal("0.80")

    def __post_init__(self) -> None:
        if not self.org_id.strip():
            raise ValueError("Organisation ID is required.")
        if not isinstance(self.limit, Decimal):
            raise TypeError("Budget limit must use Decimal.")
        if self.limit <= 0:
            raise ValueError("Budget limit must be greater than zero.")
        if not isinstance(self.alert_threshold, Decimal):
            raise TypeError("Alert threshold must use Decimal.")
        if not Decimal("0") < self.alert_threshold <= Decimal("1"):
            raise ValueError(
                "Alert threshold must be greater than zero "
                "and no greater than one."
            )
        if len(self.currency) != 3 or not self.currency.isupper():
            raise ValueError("Currency must be a three-letter uppercase code.")


@dataclass(frozen=True)
class BudgetAlert:
    org_id: str
    job_id: str | None
    alert_type: str
    current_spend: Decimal
    budget_limit: Decimal
    currency: str
    threshold: Decimal


@dataclass(frozen=True)
class BudgetStatus:
    org_id: str
    job_id: str | None
    current_spend: Decimal
    budget_limit: Decimal
    remaining: Decimal
    currency: str
    exceeded: bool
    alert_triggered: bool


AlertHandler = Callable[[BudgetAlert], None]


class BudgetManager:
    """Checks estimated spend before optional LLM operations."""

    def __init__(
        self,
        usage_collection: Collection,
        policies: list[BudgetPolicy] | None = None,
        alert_handler: AlertHandler | None = None,
        policy_collection: Collection | None = None,
    ) -> None:
        self.collection = usage_collection
        self.policy_collection = policy_collection
        self.alert_handler = alert_handler
        self._policies: dict[tuple[str, str | None], BudgetPolicy] = {}

        for policy in policies or []:
            key = (policy.org_id, policy.job_id)
            if key in self._policies:
                raise ValueError(
                    "Duplicate budget policy for organisation/job."
                )
            self._policies[key] = policy

        # Process-local deduplication only. This is not durable delivery.
        self._alerted: set[tuple[str, str | None, str]] = set()

    @staticmethod
    def _decimal(value: object) -> Decimal:
        if isinstance(value, Decimal128):
            return value.to_decimal()
        if isinstance(value, Decimal):
            return value
        if isinstance(value, int) and not isinstance(value, bool):
            return Decimal(value)
        if isinstance(value, float):
            raise TypeError(
                "Binary floating-point cost values are not accepted."
            )
        raise TypeError(
            f"Unsupported stored cost type: {type(value).__name__}"
        )

    def _database_policy(
        self,
        org_id: str,
        job_id: str | None,
    ) -> BudgetPolicy | None:
        if self.policy_collection is None:
            return None

        # A job-specific policy overrides the organisation-wide policy.
        if job_id is not None:
            document = self.policy_collection.find_one(
                {
                    "org_id": org_id,
                    "job_id": job_id,
                    "enabled": True,
                }
            )
            if document is not None:
                return self._parse_policy(document)

        document = self.policy_collection.find_one(
            {
                "org_id": org_id,
                "job_id": None,
                "enabled": True,
            }
        )
        if document is None:
            return None

        return self._parse_policy(document)

    @classmethod
    def _parse_policy(cls, document: dict) -> BudgetPolicy:
        raw_limit = document.get("budget_limit")
        raw_threshold = document.get(
            "alert_threshold",
            Decimal("0.80"),
        )
        return BudgetPolicy(
            org_id=document["org_id"],
            job_id=document.get("job_id"),
            limit=cls._decimal(raw_limit),
            currency=document.get("currency", "USD"),
            alert_threshold=cls._decimal(raw_threshold),
        )

    def _policy_for(
        self,
        context: LLMUsageContext,
    ) -> BudgetPolicy | None:
        job_key = (context.org_id, context.job_id)
        org_key = (context.org_id, None)

        if job_key in self._policies:
            return self._policies[job_key]
        if org_key in self._policies:
            return self._policies[org_key]

        return self._database_policy(
            context.org_id,
            context.job_id,
        )

    def current_spend(
        self,
        org_id: str,
        currency: str,
        job_id: str | None = None,
    ) -> Decimal:
        query: dict[str, object] = {
            "org_id": org_id,
            "currency": currency,
            "status": "SUCCESS",
        }

        if job_id is not None:
            query["job_id"] = job_id

        total = Decimal("0")
        for document in self.collection.find(
            query,
            {"est_cost": 1},
        ):
            value = document.get("est_cost")
            if value is not None:
                total += self._decimal(value)

        return total

    def check(
        self,
        context: LLMUsageContext,
    ) -> BudgetStatus | None:
        policy = self._policy_for(context)
        if policy is None:
            return None

        if context.currency != policy.currency:
            raise ValueError(
                "Usage currency does not match configured budget currency."
            )

        spend = self.current_spend(
            org_id=context.org_id,
            currency=policy.currency,
            job_id=policy.job_id,
        )

        remaining = max(Decimal("0"), policy.limit - spend)
        exceeded = spend >= policy.limit
        threshold_reached = (
            spend >= policy.limit * policy.alert_threshold
        )
        alert_triggered = False

        if threshold_reached:
            alert_type = (
                "BUDGET_EXCEEDED" if exceeded else "BUDGET_WARNING"
            )
            alert_key = (
                policy.org_id,
                policy.job_id,
                alert_type,
            )

            if alert_key not in self._alerted:
                alert = BudgetAlert(
                    org_id=policy.org_id,
                    job_id=policy.job_id,
                    alert_type=alert_type,
                    current_spend=spend,
                    budget_limit=policy.limit,
                    currency=policy.currency,
                    threshold=policy.alert_threshold,
                )

                if self.alert_handler is not None:
                    try:
                        self.alert_handler(alert)
                    except Exception:
                        logger.exception(
                            "LLM budget alert handler failed for org %s",
                            policy.org_id,
                        )

                self._alerted.add(alert_key)
                alert_triggered = True

        return BudgetStatus(
            org_id=policy.org_id,
            job_id=policy.job_id,
            current_spend=spend,
            budget_limit=policy.limit,
            remaining=remaining,
            currency=policy.currency,
            exceeded=exceeded,
            alert_triggered=alert_triggered,
        )

    def enforce_optional_call(
        self,
        context: LLMUsageContext,
    ) -> BudgetStatus | None:
        status = self.check(context)

        if status is not None and status.exceeded:
            raise BudgetExceededError(
                "Optional LLM call blocked because the configured "
                "organisation/job budget has been reached."
            )

        return status
