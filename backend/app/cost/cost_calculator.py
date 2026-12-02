"""Deterministic estimated LLM cost calculation."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Mapping


MONEY_QUANTUM = Decimal("0.000001")
ONE_MILLION = Decimal("1000000")


class PricingConfigurationError(ValueError):
    """Raised when a model has no valid pricing configuration."""


@dataclass(frozen=True)
class CostRate:
    provider: str
    model: str
    input_cost_per_million: Decimal
    output_cost_per_million: Decimal
    currency: str = "USD"
    price_version: str = "manual-v1"

    def __post_init__(self) -> None:
        if not self.provider.strip() or not self.model.strip():
            raise PricingConfigurationError(
                "Provider and model are required."
            )

        if self.input_cost_per_million < 0:
            raise PricingConfigurationError(
                "Input token rate cannot be negative."
            )

        if self.output_cost_per_million < 0:
            raise PricingConfigurationError(
                "Output token rate cannot be negative."
            )

        if len(self.currency) != 3 or not self.currency.isupper():
            raise PricingConfigurationError(
                "Currency must be a three-letter uppercase code."
            )

        if not self.price_version.strip():
            raise PricingConfigurationError(
                "Price version is required."
            )


@dataclass(frozen=True)
class CostEstimate:
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    input_cost: Decimal
    output_cost: Decimal
    total_cost: Decimal
    currency: str
    price_version: str
    is_estimate: bool = True


class CostCalculator:
    """Calculates estimated cost using explicitly supplied model rates."""

    def __init__(
        self,
        rates: Mapping[tuple[str, str], CostRate],
    ) -> None:
        self._rates = dict(rates)

        for key, rate in self._rates.items():
            if key != (rate.provider, rate.model):
                raise PricingConfigurationError(
                    "Pricing key must match its provider and model."
                )

    def estimate(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> CostEstimate:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("Token counts cannot be negative.")

        rate = self._rates.get((provider, model))

        if rate is None:
            raise PricingConfigurationError(
                f"No pricing configured for {provider}/{model}."
            )

        input_cost = (
            Decimal(input_tokens)
            * rate.input_cost_per_million
            / ONE_MILLION
        )

        output_cost = (
            Decimal(output_tokens)
            * rate.output_cost_per_million
            / ONE_MILLION
        )

        total = (input_cost + output_cost).quantize(
            MONEY_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

        return CostEstimate(
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            input_cost=input_cost.quantize(
                MONEY_QUANTUM,
                rounding=ROUND_HALF_UP,
            ),
            output_cost=output_cost.quantize(
                MONEY_QUANTUM,
                rounding=ROUND_HALF_UP,
            ),
            total_cost=total,
            currency=rate.currency,
            price_version=rate.price_version,
        )