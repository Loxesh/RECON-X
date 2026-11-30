"""Read-only validation of agent outputs and supporting evidence."""

from app.agents.base_agent import AgentContext, BaseAgent
from app.agents.tool_registry import ToolRegistry
from app.agents.validation_agent.schemas import (
    ValidationAgentInput,
    ValidationAgentOutput,
    ValidationIssue,
)
from app.models.enums import RiskLevel


class ValidationAgent(
    BaseAgent[ValidationAgentInput, ValidationAgentOutput]
):
    """Checks evidence, tenant ownership, risk policy and report consistency.

    This agent has no mutation tools and never writes to domain records.
    """

    agent_name = "validation_agent"
    input_model = ValidationAgentInput
    output_model = ValidationAgentOutput

    def __init__(
        self,
        *,
        tool_registry: ToolRegistry,
        timeout_seconds: float = 30.0,
    ) -> None:
        super().__init__(
            tool_registry=tool_registry,
            timeout_seconds=timeout_seconds,
        )

    async def execute(
        self,
        input_data: ValidationAgentInput,
        context: AgentContext,
    ) -> ValidationAgentOutput:
        issues: list[ValidationIssue] = []

        evidence_by_id = {
            item.evidence_id: item
            for item in input_data.source_evidence
        }

        if len(evidence_by_id) != len(input_data.source_evidence):
            issues.append(
                ValidationIssue(
                    code="DUPLICATE_SOURCE_EVIDENCE",
                    message="Source evidence contains duplicate evidence IDs.",
                )
            )

        verified_ids: list[str] = []

        for evidence_id in input_data.candidate.evidence_ids:
            evidence = evidence_by_id.get(evidence_id)

            if evidence is None:
                issues.append(
                    ValidationIssue(
                        code="EVIDENCE_NOT_FOUND",
                        message=f"Referenced evidence '{evidence_id}' was not supplied.",
                    )
                )
                continue

            if evidence.org_id != context.org_id:
                issues.append(
                    ValidationIssue(
                        code="TENANT_MISMATCH",
                        message="Evidence belongs to a different organisation.",
                    )
                )
                continue

            verified_ids.append(evidence_id)

        available_record_ids = {
            item.record_id
            for item in input_data.source_evidence
            if item.org_id == context.org_id
        }

        for record_id in input_data.candidate.record_ids:
            if record_id not in available_record_ids:
                issues.append(
                    ValidationIssue(
                        code="RECORD_NOT_SUPPORTED",
                        message=f"Record '{record_id}' has no supplied same-tenant evidence.",
                    )
                )

        candidate = input_data.candidate

        if candidate.risk_score is not None or candidate.risk_level is not None:
            if (
                candidate.risk_score is None
                or candidate.risk_level is None
                or input_data.risk_policy is None
            ):
                issues.append(
                    ValidationIssue(
                        code="RISK_POLICY_CONTEXT_MISSING",
                        message="Risk score, risk level and organisation policy must all be supplied together.",
                    )
                )
            else:
                issues.extend(
                    self._validate_risk_classification(
                        candidate.risk_score,
                        candidate.risk_level,
                        input_data.risk_policy.medium_risk_threshold,
                        input_data.risk_policy.high_risk_threshold,
                    )
                )

        totals = input_data.report_totals
        if totals is not None and totals.expected_total != totals.actual_total:
            issues.append(
                ValidationIssue(
                    code="REPORT_TOTAL_MISMATCH",
                    message="Actual report total does not equal the expected total.",
                )
            )

        return ValidationAgentOutput(
            valid=not issues,
            issues=tuple(issues),
            verified_evidence_ids=tuple(sorted(verified_ids)),
        )

    @staticmethod
    def _validate_risk_classification(
        score: int,
        level: RiskLevel,
        medium_threshold: int,
        high_threshold: int,
    ) -> list[ValidationIssue]:
        if high_threshold <= medium_threshold:
            return [
                ValidationIssue(
                    code="INVALID_RISK_POLICY",
                    message="High-risk threshold must exceed medium-risk threshold.",
                )
            ]

        if score >= high_threshold:
            expected = RiskLevel.HIGH
        elif score >= medium_threshold:
            expected = RiskLevel.MEDIUM
        else:
            expected = RiskLevel.LOW

        if level != expected:
            return [
                ValidationIssue(
                    code="RISK_POLICY_MISMATCH",
                    message="Risk classification does not match the supplied organisation policy.",
                )
            ]

        return []