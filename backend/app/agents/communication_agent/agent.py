
"""Communication Agent using explicitly registered notification capabilities."""

from app.agents.base_agent import AgentContext, BaseAgent
from app.agents.communication_agent.schemas import (
    CommunicationAgentInput,
    CommunicationAgentOutput,
    DeliveryToolInput,
    DeliveryToolOutput,
)


class CommunicationAgent(BaseAgent):
    """Enqueue approved notifications through a granted capability."""

    agent_name = "communication_agent"
    delivery_tool_name = "notification.enqueue"

    input_model = CommunicationAgentInput
    output_model = CommunicationAgentOutput

    async def execute(
        self,
        input_data: CommunicationAgentInput,
        context: AgentContext,
    ) -> CommunicationAgentOutput:
        """Validate trusted context and enqueue an approved notification."""

        if input_data.event.job_id != context.job_id:
            raise ValueError(
                "Notification job does not match agent context."
            )

        if input_data.event.workflow_run_id != context.workflow_run_id:
            raise ValueError(
                "Notification workflow does not match agent context."
            )

        payload = DeliveryToolInput(
            org_id=context.org_id,
            event_id=input_data.event.event_id,
            event_type=input_data.event.event_type,
            job_id=input_data.event.job_id,
            workflow_run_id=input_data.event.workflow_run_id,
            recipient_id=input_data.recipient_id,
            channel=input_data.channel,
            message_context=input_data.message_context,
            idempotency_key=input_data.idempotency_key,
        )

        result = await self.invoke_tool(
            tool_name=self.delivery_tool_name,
            payload=payload.model_dump(mode="python"),
        )

        outbox_result = DeliveryToolOutput.model_validate(result)

        return CommunicationAgentOutput(
            event_id=input_data.event.event_id,
            idempotency_key=input_data.idempotency_key,
            status=outbox_result.status,
            delivery_reference=outbox_result.delivery_reference,
            error_code=outbox_result.error_code,
        )
