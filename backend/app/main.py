
import logging
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pymongo.errors import PyMongoError

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import (
    close_mongo_client,
    create_mongo_client,
    ping_mongodb,
)
from app.core.exceptions import register_exception_handlers
from app.core.middleware import RequestContextMiddleware
from app.cost.budget_manager import BudgetAlert, BudgetManager
from app.cost.cost_calculator import CostCalculator, CostRate
from app.cost.token_tracker import TokenTracker
from app.llm.gateway import create_llm_gateway
from app.llm.usage import LLMUsageRecorder
from app.observability.health import get_database_health


logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

logger = logging.getLogger("recon_x.api")


def log_budget_alert(alert: BudgetAlert) -> None:
    """Emit a structured warning for the configured budget threshold."""

    logger.warning(
        "LLM budget alert: type=%s org_id=%s job_id=%s "
        "spend=%s limit=%s currency=%s threshold=%s",
        alert.alert_type,
        alert.org_id,
        alert.job_id,
        alert.current_spend,
        alert.budget_limit,
        alert.currency,
        alert.threshold,
    )


def build_cost_calculator() -> CostCalculator:
    """
    Build explicit development pricing configuration.

    The mock provider reports zero tokens and therefore has a zero-cost
    development rate. Real provider rates must be configured explicitly
    after their pricing has been verified.
    """

    mock_rate = CostRate(
        provider="mock",
        model="mock-v1",
        input_cost_per_million=Decimal("0"),
        output_cost_per_million=Decimal("0"),
        currency="USD",
        price_version="mock-zero-v1",
    )

    return CostCalculator(
        rates={
            ("mock", "mock-v1"): mock_rate,
        }
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage shared application and database resources."""

    app.state.mongodb_client = None
    app.state.mongodb_database = None
    app.state.mongodb_healthy = False
    app.state.llm_gateway = None
    app.state.token_tracker = None
    app.state.budget_manager = None
    app.state.llm_usage_recorder = None

    try:
        client = create_mongo_client()
        app.state.mongodb_client = client
        app.state.mongodb_database = client[settings.mongodb_database]
        app.state.mongodb_healthy = ping_mongodb(client)

        if app.state.mongodb_healthy:
            logger.info("MongoDB connection established.")

            database = app.state.mongodb_database

            usage_recorder = LLMUsageRecorder(
                database["llm_usage"]
            )
            token_tracker = TokenTracker(
                calculator=build_cost_calculator(),
                recorder=usage_recorder,
            )
            budget_manager = BudgetManager(
                usage_collection=database["llm_usage"],
                policies=[],
                alert_handler=log_budget_alert,
                policy_collection=database["llm_budgets"],
            )
            llm_gateway = create_llm_gateway(
                configuration=settings,
                token_tracker=token_tracker,
                budget_manager=budget_manager,
            )

            app.state.llm_usage_recorder = usage_recorder
            app.state.token_tracker = token_tracker
            app.state.budget_manager = budget_manager
            app.state.llm_gateway = llm_gateway

            logger.info(
                "LLM gateway, token tracking and budget checks initialized."
            )
        else:
            logger.warning(
                "MongoDB is unavailable. Database-backed LLM tracking "
                "and budget enforcement are disabled."
            )

    except (PyMongoError, RuntimeError, ValueError):
        logger.exception("Application resource initialization failed")
        app.state.mongodb_healthy = False

    try:
        yield
    finally:
        close_mongo_client(
            getattr(app.state, "mongodb_client", None)
        )

        app.state.mongodb_client = None
        app.state.mongodb_database = None
        app.state.mongodb_healthy = False
        app.state.llm_gateway = None
        app.state.token_tracker = None
        app.state.budget_manager = None
        app.state.llm_usage_recorder = None


app = FastAPI(
    title=settings.app_name,
    description=(
        "Financial reconciliation and "
        "discrepancy investigation platform."
    ),
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Request-ID",
        "Idempotency-Key",
    ],
    expose_headers=["X-Request-ID"],
)

register_exception_handlers(app)

app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)


@app.get(
    f"{settings.api_v1_prefix}/health",
    tags=["Health"],
    summary="Check API health",
)
async def health_check() -> dict:
    """Check whether the API process is running."""

    return {
        "status": "healthy",
        "service": "recon-x-api",
        "api_version": "v1",
    }


@app.get(
    f"{settings.api_v1_prefix}/ready",
    tags=["Health"],
    summary="Check application readiness",
)
async def readiness_check(request: Request) -> dict:
    """Check whether the application and MongoDB are ready."""

    mongodb_healthy = get_database_health(request)

    if not mongodb_healthy:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "database": "unavailable",
            },
        )

    return {
        "status": "ready",
        "service": "recon-x-api",
        "database": "connected",
    }
