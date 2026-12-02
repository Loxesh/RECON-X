"""LLM token and estimated-cost tracking."""

from app.cost.cost_calculator import CostCalculator, CostEstimate
from app.llm.schemas import LLMResponse, LLMUsageContext
from app.llm.usage import LLMUsageRecorder


class TokenTracker:
    """Calculates and records provider usage through the existing recorder."""

    def __init__(
        self,
        calculator: CostCalculator,
        recorder: LLMUsageRecorder,
    ) -> None:
        self.calculator = calculator
        self.recorder = recorder

    def track(
        self,
        context: LLMUsageContext,
        response: LLMResponse,
    ) -> CostEstimate:
        estimate = self.calculator.estimate(
            provider=response.provider,
            model=response.model,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
        )

        if estimate.currency != context.currency:
            raise ValueError(
                "Calculated cost currency does not match usage context."
            )

        updated_context = context.model_copy(
            update={
                "estimated_cost": estimate.total_cost,
                "price_version": estimate.price_version,
            }
        )

        self.recorder.record(updated_context, response)

        return estimate