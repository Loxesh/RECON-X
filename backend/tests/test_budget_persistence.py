
from decimal import Decimal

from app.cost.budget_manager import BudgetManager
from app.llm.schemas import LLMUsageContext


class FakeCollection:
    def __init__(self, documents):
        self.documents = documents

    def find_one(self, query):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                return document
        return None

    def find(self, query, projection):
        return [
            document
            for document in self.documents
            if all(
                document.get(key) == value
                for key, value in query.items()
            )
        ]


def make_context(
    org_id="org-1",
    job_id="job-1",
):
    return LLMUsageContext(
        org_id=org_id,
        job_id=job_id,
        agent_name="test-agent",
        task="test-task",
        correlation_id="correlation-1",
        estimated_cost=Decimal("0"),
        price_version="test-v1",
        currency="USD",
    )


def make_manager(policy_documents, usage_documents=None):
    return BudgetManager(
        usage_collection=FakeCollection(usage_documents or []),
        policies=[],
        policy_collection=FakeCollection(policy_documents),
    )


def test_database_organisation_policy_is_loaded():
    manager = make_manager([
        {
            "org_id": "org-1",
            "job_id": None,
            "budget_limit": Decimal("10"),
            "currency": "USD",
            "alert_threshold": Decimal("0.80"),
            "enabled": True,
        }
    ])

    status = manager.check(make_context())

    assert status is not None
    assert status.budget_limit == Decimal("10")
    assert status.current_spend == Decimal("0")
    assert status.exceeded is False


def test_job_policy_overrides_organisation_policy():
    manager = make_manager([
        {
            "org_id": "org-1",
            "job_id": None,
            "budget_limit": Decimal("100"),
            "currency": "USD",
            "alert_threshold": Decimal("0.80"),
            "enabled": True,
        },
        {
            "org_id": "org-1",
            "job_id": "job-1",
            "budget_limit": Decimal("5"),
            "currency": "USD",
            "alert_threshold": Decimal("0.80"),
            "enabled": True,
        },
    ])

    status = manager.check(make_context())

    assert status is not None
    assert status.budget_limit == Decimal("5")
    assert status.job_id == "job-1"


def test_disabled_policy_is_not_used():
    manager = make_manager([
        {
            "org_id": "org-1",
            "job_id": None,
            "budget_limit": Decimal("10"),
            "currency": "USD",
            "alert_threshold": Decimal("0.80"),
            "enabled": False,
        }
    ])

    assert manager.check(make_context()) is None


def test_persisted_budget_blocks_optional_call_at_limit():
    manager = make_manager(
        [
            {
                "org_id": "org-1",
                "job_id": None,
                "budget_limit": Decimal("10"),
                "currency": "USD",
                "alert_threshold": Decimal("0.80"),
                "enabled": True,
            }
        ],
        [
            {
                "org_id": "org-1",
                "job_id": "job-old",
                "currency": "USD",
                "status": "SUCCESS",
                "est_cost": Decimal("10"),
            }
        ],
    )

    status = manager.check(make_context())

    assert status is not None
    assert status.exceeded is True
    assert status.remaining == Decimal("0")
