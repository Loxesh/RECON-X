
"""Create MongoDB indexes for persistent LLM budget policies."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.database import close_mongo_client, create_mongo_client


def create_budget_indexes(database) -> str:
    """Create the unique organisation/job budget policy index."""

    return database["llm_budgets"].create_index(
        [("org_id", 1), ("job_id", 1)],
        unique=True,
        name="uq_llm_budgets_org_job",
    )


def main() -> None:
    client = create_mongo_client()
    try:
        database = client[settings.mongodb_database]
        index_name = create_budget_indexes(database)
        print(
            "LLM budget index created/verified: "
            f"{database.name}.llm_budgets.{index_name}"
        )
    finally:
        close_mongo_client(client)


if __name__ == "__main__":
    main()
