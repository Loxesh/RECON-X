"""Reporting Agent for deterministic report dataset preparation."""

from datetime import datetime, timezone
from typing import Any

from app.agents.base_agent import AgentContext, BaseAgent
from app.agents.reporting_agent.schemas import (
    ReportAgentInput,
    ReportAgentOutput,
    ReportDataset,
)


class ReportingAgent(BaseAgent):
    """
    Prepare report datasets from verified reconciliation aggregates.

    The agent:
    - Accepts data from the trusted workflow orchestrator.
    - Checks job and workflow context consistency.
    - Preserves deterministic figures and audit references.
    - Carries forward the verified human approval reference.
    - Does not generate PDF/XLSX files or modify database records.
    """

    agent_name = "reporting_agent"
    input_model = ReportAgentInput
    output_model = ReportAgentOutput

    async def execute(
        self,
        input_data: ReportAgentInput,
        context: AgentContext,
    ) -> ReportAgentOutput:
        """Prepare a validated report dataset."""

        if input_data.job_id != context.job_id:
            raise ValueError(
                "Report job ID does not match the agent context."
            )

        if (
            input_data.approval.workflow_run_id
            != context.workflow_run_id
        ):
            raise ValueError(
                "Approval workflow does not match the agent context."
            )

        generated_at = datetime.now(timezone.utc)

        dataset = ReportDataset(
            job_id=input_data.job_id,
            report_format=input_data.report_format,
            figures_snapshot=input_data.verified_aggregates,
            audit_references=input_data.audit_references,
            approval_id=input_data.approval.approval_id,
            approved_by=input_data.approval.approved_by,
            approved_at=input_data.approval.approved_at,
            workflow_run_id=input_data.approval.workflow_run_id,
            generated_at=generated_at,
        )

        return ReportAgentOutput(dataset=dataset)