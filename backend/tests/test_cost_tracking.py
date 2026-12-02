from decimal import Decimal

import pytest
from bson.decimal128 import Decimal128

from app.cost.budget_manager import (
    BudgetExceededError,
    BudgetManager,
    BudgetPolicy,
)
from app.cost.cost_calculator import (
    CostCalculator,
    CostRate,
    PricingConfigurationError,
)
from app.cost.token_tracker import TokenTracker
from app.llm.schemas import LLMResponse, LLMUsageContext


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = list(documents or [])
        self.inserted = []

    def find(self, query, projection=None):
        return [
            document
            for document in self.documents
            if all(
                document.get(key) == value
                for key, value in query.items()
            )
        ]

    def insert_one(self, document):
        self.inserted.append(document)
        self.documents.append(document)


class FakeRecorder:
    def __init__(self):
        self.records = []

    def record(self, context, response):
        self.records.append((context, response))


def make_context(
    org_id="org-1",
    job_id="job-1",
    currency="USD",
):
    return LLMUsageContext(
        org_id=org_id,
        job_id=job_id,
        agent_name="investigation",
        task="analysis",
        tier="standard",
        correlation_id="corr-1",
        estimated_cost=Decimal("0"),
        price_version="test-v1",
        currency=currency,
    )


def make_response(
    input_tokens=1000,
    output_tokens=500,
):
    return LLMResponse(
        content="Mock response",
        provider="mock",
        model="mock-model",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=120,
    )


def make_calculator():
    rate = CostRate(
        provider="mock",
        model="mock-model",
        input_cost_per_million=Decimal("2"),
        output_cost_per_million=Decimal("4"),
        currency="USD",
        price_version="test-v1",
    )

    return CostCalculator({
        ("mock", "mock-model"): rate,
    })


def test_calculator_estimates_input_and_output_cost():
    calculator = make_calculator()

    estimate = calculator.estimate(
        provider="mock",
        model="mock-model",
        input_tokens=1_000_000,
        output_tokens=500_000,
    )

    assert estimate.input_cost == Decimal("2.000000")
    assert estimate.output_cost == Decimal("2.000000")
    assert estimate.total_cost == Decimal("4.000000")
    assert estimate.is_estimate is True


def test_calculator_rejects_unknown_model():
    calculator = make_calculator()

    with pytest.raises(PricingConfigurationError):
        calculator.estimate(
            provider="unknown",
            model="unknown",
            input_tokens=10,
            output_tokens=10,
        )


def test_calculator_rejects_negative_tokens():
    calculator = make_calculator()

    with pytest.raises(ValueError):
        calculator.estimate(
            provider="mock",
            model="mock-model",
            input_tokens=-1,
            output_tokens=10,
        )


def test_token_tracker_reuses_existing_recorder():
    calculator = make_calculator()
    recorder = FakeRecorder()
    tracker = TokenTracker(calculator, recorder)

    context = make_context()
    response = make_response()

    estimate = tracker.track(context, response)

    assert estimate.total_cost == Decimal("0.004000")
    assert len(recorder.records) == 1

    saved_context, saved_response = recorder.records[0]

    assert saved_context.estimated_cost == Decimal("0.004000")
    assert saved_context.price_version == "test-v1"
    assert saved_response is response


def test_budget_policy_rejects_invalid_limit():
    with pytest.raises(ValueError):
        BudgetPolicy(
            org_id="org-1",
            limit=Decimal("0"),
        )


def test_budget_manager_calculates_tenant_spend():
    collection = FakeCollection([
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("3.25"),
        },
        {
            "org_id": "org-1",
            "job_id": "job-2",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("2.00"),
        },
        {
            "org_id": "org-2",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("100.00"),
        },
    ])

    manager = BudgetManager(
        usage_collection=collection,
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
            )
        ],
    )

    spend = manager.current_spend(
        org_id="org-1",
        currency="USD",
    )

    assert spend == Decimal("5.25")


def test_job_budget_is_scoped_to_job():
    collection = FakeCollection([
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("8.00"),
        },
        {
            "org_id": "org-1",
            "job_id": "job-2",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("2.00"),
        },
    ])

    manager = BudgetManager(
        usage_collection=collection,
        policies=[
            BudgetPolicy(
                org_id="org-1",
                job_id="job-1",
                limit=Decimal("10"),
            )
        ],
    )

    status = manager.check(
        make_context(job_id="job-1")
    )

    assert status is not None
    assert status.current_spend == Decimal("8.00")
    assert status.remaining == Decimal("2.00")


def test_budget_warning_event_is_emitted():
    collection = FakeCollection([
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("8.50"),
        },
    ])

    alerts = []

    manager = BudgetManager(
        usage_collection=collection,
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
                alert_threshold=Decimal("0.80"),
            )
        ],
        alert_handler=alerts.append,
    )

    status = manager.check(make_context())

    assert status is not None
    assert status.alert_triggered is True
    assert len(alerts) == 1
    assert alerts[0].alert_type == "BUDGET_WARNING"
    assert alerts[0].current_spend == Decimal("8.50")


def test_budget_alert_is_not_repeated_in_same_manager():
    collection = FakeCollection([
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("8.50"),
        },
    ])

    alerts = []

    manager = BudgetManager(
        usage_collection=collection,
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
            )
        ],
        alert_handler=alerts.append,
    )

    manager.check(make_context())
    manager.check(make_context())

    assert len(alerts) == 1


def test_budget_exceeded_blocks_optional_call():
    collection = FakeCollection([
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "currency": "USD",
            "status": "SUCCESS",
            "est_cost": Decimal128("10.00"),
        },
    ])

    manager = BudgetManager(
        usage_collection=collection,
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
            )
        ],
    )

    with pytest.raises(BudgetExceededError):
        manager.enforce_optional_call(make_context())


def test_budget_manager_does_not_block_when_no_policy_exists():
    manager = BudgetManager(
        usage_collection=FakeCollection(),
        policies=[],
    )

    assert manager.enforce_optional_call(make_context()) is None


def test_budget_manager_rejects_currency_mismatch():
    manager = BudgetManager(
        usage_collection=FakeCollection(),
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
                currency="USD",
            )
        ],
    )

    with pytest.raises(ValueError):
        manager.check(make_context(currency="INR"))


def test_budget_manager_rejects_float_cost_values():
    manager = BudgetManager(
        usage_collection=FakeCollection([
            {
                "org_id": "org-1",
                "currency": "USD",
                "status": "SUCCESS",
                "est_cost": 1.25,
            },
        ]),
        policies=[
            BudgetPolicy(
                org_id="org-1",
                limit=Decimal("10"),
            )
        ],
    )

    with pytest.raises(TypeError):
        manager.current_spend("org-1", "USD")