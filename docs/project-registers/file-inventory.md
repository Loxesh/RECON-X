
# RECON X - File Inventory

**Last Updated:** 2 December 2026

## Root Structure

| Path | Purpose |
|---|---|
| README.md | Project overview and setup information |
| .gitignore | Excludes secrets, environments, private uploads and generated files |
| backend/ | FastAPI backend |
| frontend/ | React + Vite frontend |
| docker/ | Local container configuration for S3-compatible storage |
| scripts/ | Project utility scripts |
| sample_data/ | Sample input data |
| docs/ | Project documentation and registers |
| .github/workflows/ | CI workflow directory |

## Docker Configuration

| File | Purpose |
|---|---|
| docker/docker-compose.yml | Local SILO S3-compatible object storage and Redis service configuration |

## Backend Files

| File | Purpose |
|---|---|
| backend/.env.example | Safe local environment configuration template |
| backend/pyproject.toml | Python project configuration and dependencies |
| backend/app/__init__.py | Backend application package |
| backend/app/main.py | FastAPI application, lifespan management, middleware, routers and health endpoints |

## Core Configuration and Infrastructure

| File | Purpose |
|---|---|
| backend/app/core/__init__.py | Core configuration package |
| backend/app/core/config.py | Central Pydantic Settings configuration loader |
| backend/app/core/database.py | MongoDB client creation, ping and shutdown utilities |
| backend/app/core/security.py | Password hashing, password verification and JWT token utilities |
| backend/app/core/permissions.py | Role-based access control and permission definitions |
| backend/app/core/exceptions.py | Centralized API exception handlers and error responses |
| backend/app/core/middleware.py | Request ID handling, request context and HTTP request logging |

## Observability

| File | Purpose |
|---|---|
| backend/app/observability/__init__.py | Observability package |
| backend/app/observability/health.py | MongoDB health and readiness status helper |

## MongoDB Document Models

| File | Purpose |
|---|---|
| backend/app/models/__init__.py | MongoDB document models package |
| backend/app/models/base.py | Shared document fields, ObjectId validation and tenant document base |
| backend/app/models/enums.py | Shared model enumerations |
| backend/app/models/bson.py | Decimal128 conversion and BSON serialization helpers |
| backend/app/models/organization.py | Organization document and configuration models |
| backend/app/models/user.py | Tenant-owned user document model |
| backend/app/models/uploaded_file.py | Uploaded financial file and file period models |
| backend/app/models/ingestion_job.py | File ingestion job and ingestion result models |
| backend/app/models/transaction.py | Normalized financial transaction document model |
| backend/app/models/reconciliation_job.py | Reconciliation job, period and file reference models |
| backend/app/models/match_result.py | Deterministic transaction match result model |
| backend/app/models/exception.py | Reconciliation exception and status history models |
| backend/app/models/investigation.py | Exception investigation and validation models |
| backend/app/models/agent_execution.py | Agent execution tracking model |
| backend/app/models/workflow_run.py | Workflow execution and step tracking models |
| backend/app/models/approval.py | Human approval decision document model |
| backend/app/models/audit_event.py | Audit event, actor and resource models |
| backend/app/models/report.py | Generated reconciliation report and signoff models |
| backend/app/models/llm_usage.py | LLM usage and estimated cost tracking model |

## API Schemas

| File | Purpose |
|---|---|
| backend/app/schemas/__init__.py | API schemas package |
| backend/app/schemas/common.py | Shared API response and pagination schemas |
| backend/app/schemas/auth.py | Authentication request, token and current-user response schemas |
| backend/app/schemas/upload.py | Upload metadata and upload response schemas |
| backend/app/schemas/job.py | Reconciliation job request, response and period schemas |
| backend/app/schemas/transaction.py | Transaction response, filters and amount summary schemas |
| backend/app/schemas/exception.py | Exception response, filters, assignment and status update schemas |
| backend/app/schemas/investigation.py | Investigation request, response and validation schemas |
| backend/app/schemas/report.py | Report generation request, response and signoff schemas |

## API Routing and Dependencies

| File | Purpose |
|---|---|
| backend/app/api/v1/router.py | Central versioned API router |
| backend/app/api/v1/routers/auth.py | Login and authenticated current-user endpoints |
| backend/app/api/v1/routers/uploads.py | Authenticated upload, idempotency handling and ingestion status endpoints |
| backend/app/api/deps/auth_deps.py | Current-user authentication and permission dependency functions |
| backend/app/api/deps/tenant_deps.py | Trusted organization context from authenticated user identity |

## Services

| File | Purpose |
|---|---|
| backend/app/services/auth_service.py | User authentication, organization validation and active-user retrieval |
| backend/app/services/upload_service.py | Tenant-scoped upload registration, idempotency, duplicate detection and ingestion job lifecycle |

## Repositories

| File | Purpose |
|---|---|
| backend/app/repositories/__init__.py | Repository package |
| backend/app/repositories/base.py | Base tenant-scoped MongoDB repository and CRUD operations |
| backend/app/repositories/tenant_collections.py | Tenant-scoped repositories for organization-owned collections |
| backend/app/repositories/organization.py | Organization repository |
| backend/app/repositories/audit_event.py | Append-only audit event repository interface |

## Ingestion

File	Purpose
backend/app/ingestion/__init__.py	Ingestion package
backend/app/ingestion/file_validator.py	File extension, MIME type, size, CSV and XLSX validation
backend/app/ingestion/csv_xlsx_parser.py	CSV and multi-sheet XLSX parsing with source-row and sheet information preservation
backend/app/ingestion/header_mapper.py	Maps bank, ledger and gateway column aliases into canonical transaction fields
backend/app/ingestion/validators.py	Validates mapped transaction rows and preserves row-level validation issues
backend/app/ingestion/normalizer.py      Normalizes dates, Decimal amounts, currencies, directions, references and descriptions
backend/app/ingestion/provenance.py      Preserves source file and row provenance and generates deterministic SHA-256 fingerprints

## Integrations

| File | Purpose |
|---|---|
| backend/app/integrations/__init__.py | External integration package |
| backend/app/integrations/object_storage.py | Provider-independent storage interface with private local and boto3-based S3-compatible implementations |
| backend/app/workers/__init__.py | Background workers package |
| backend/app/workers/celery_app.py | Celery application configuration, Redis broker and ingestion queue routing |
| backend/app/workers/tasks/__init__.py | Background task package |
| backend/app/workers/tasks/ingest_task.py | Background financial file ingestion task and job lifecycle processing |

## Sample Development Data

| File | Purpose |
|---|---|
| backend/sample_bank_statement.csv | Synthetic bank statement used for parser and ingestion testing |

## Backend Scripts

| File | Purpose |
|---|---|
| backend/scripts/create_indexes.py | Creates MongoDB indexes, including unique upload fingerprint, idempotency and ingestion job indexes |
| backend/scripts/create_dev_admin.py | Interactive setup of a development organisation and administrator account |

## Backend Tests

| File | Purpose |
|---|---|
| backend/tests/test_health.py | API health and database readiness tests |
| backend/tests/test_models.py | Collection model, tenant ownership and financial precision tests |
| backend/tests/test_repository_base.py | Base repository tenant isolation and CRUD tests |
| backend/tests/test_collection_repositories.py | Collection repository behaviour tests |
| backend/tests/test_auth.py | Password hashing, JWT and authentication endpoint tests |
| backend/tests/test_permissions.py | Role-based access control and tenant-context tests |
| backend/tests/test_api_infrastructure.py | API error handling, request middleware and infrastructure tests |
| backend/tests/test_file_validator.py | Financial file format, MIME type, size and content validation tests |
| backend/tests/test_object_storage.py | Local and mocked S3-compatible storage operation tests |
| backend/tests/test_uploads.py | Upload API, idempotency, duplicate fingerprint detection, ingestion status, storage and permission tests |
| backend/tests/test_csv_xlsx_parser.py | CSV and XLSX parser behaviour, encoding, multi-sheet and malformed input tests |
File	Purpose
backend/tests/test_header_mapping.py	Header mapping, source-specific aliases, ambiguous headers and row validation tests
| backend/tests/test_normalizer.py | Date, timezone, Decimal amount, currency, direction and reference normalization tests |
| backend/tests/test_provenance.py | Source provenance, raw-row hashing and transaction fingerprint tests |

## Local Development Files

| File | Purpose | Git Status |
|---|---|---|
| backend/.env | Local application and MongoDB Atlas configuration | Ignored |
| backend/.env.example | Shareable configuration template | Trackable |
| backend/private_uploads/ | Private local development storage for original uploaded files | Ignored |

## Frontend Files

| File | Purpose |
|---|---|
| frontend/package.json | Frontend dependencies and scripts |
| frontend/package-lock.json | Locked frontend dependency versions |
| frontend/index.html | Application HTML entry point |
| frontend/vite.config.js | Vite, React and Tailwind plugin configuration |
| frontend/eslint.config.js | ESLint configuration |
| frontend/src/main.jsx | React entry point |
| frontend/src/App.jsx | Initial RECON X dashboard shell |
| frontend/src/App.css | Reusable component styles |
| frontend/src/index.css | Global styles and design tokens |
| frontend/public/favicon.svg | Favicon asset |
| frontend/public/icons.svg | Icon asset |
| frontend/src/assets/ | Frontend assets |

## Operations Documentation

| File | Purpose |
|---|---|
| docs/operations/mongodb-atlas.md | MongoDB Atlas development setup and connection verification |
| docs/operations/mongodb-collection-schemas.md | Field definitions and sample documents for all 15 MongoDB collections |

## Project Registers

| File | Purpose |
|---|---|
| docs/project-registers/api-contract-register.md | Implemented and planned API endpoints |
| docs/project-registers/environment-variables-register.md | Environment variable tracking |
| docs/project-registers/file-inventory.md | Project file inventory |
| docs/project-registers/chapter-completion-record.md | Workbook chapter progress |

## Chapter 22 Additions

- Upload registration and ingestion job lifecycle are implemented in `backend/app/services/upload_service.py`.
- Celery background processing is configured in `backend/app/workers/` and uses Redis.
- The upload API exposes a tenant-scoped ingestion status endpoint.
- Upload idempotency and duplicate file fingerprints are enforced through service logic and MongoDB unique indexes.

## Notes

- Python virtual environments, node_modules and frontend dist output are excluded from Git.
- Local `.env` files must never be committed.
- `.env.example` must contain safe placeholders only.
- Private local uploaded files are stored under `backend/private_uploads/` and excluded from Git.
- The frontend uses JavaScript and JSX, not TypeScript.
- MongoDB Atlas is used as the development database.
- PyMongo is the approved synchronous MongoDB driver.
- The FastAPI application manages one MongoDB client through its lifespan.
- Document models are defined for all 15 RECON X collections.
- API request and response schemas are maintained separately from MongoDB document models.
- Financial values use Python Decimal and MongoDB Decimal128.
- Tenant-owned document models require an organization ID.
- Tenant-scoped repositories enforce organization-level data isolation.
- JWT authentication and role-based access control are implemented.
- Tenant identity is obtained from the authenticated user context, not directly from client input.
- API request IDs, centralized exception handling and request logging are implemented.
- MongoDB indexes are defined and created through the backend index creation script.
- Secure financial file validation, SHA-256 hashing, private object storage and upload metadata registration are implemented.
- The local S3-compatible storage service uses SILO; it is not the official MinIO server image.
- The development sample bank statement contains synthetic data only.
- The development administrator setup script prompts for credentials and hashes passwords using Argon2.
- S3-compatible storage integration is implemented using the local SILO service and boto3 adapter.
- CSV/XLSX parsing, header mapping, row validation, financial normalization and source provenance are implemented as ingestion components.
- Financial amounts are normalized using Decimal; original source rows and provenance are preserved.
- Naive transaction dates require an explicitly supplied source timezone; no local timezone is silently assumed.
- Reconciliation workflows, AI agents and frontend API integration remain in their designated implementation chapters.
- Additional modules will be recorded as implementation progresses.

## Reconciliation

| File | Purpose |
|---|---|
| backend/app/reconciliation/__init__.py | Reconciliation package |
| backend/app/reconciliation/schemas.py | Immutable matching input, output, outcome, rule and evidence schemas |
| backend/app/reconciliation/rules.py | Validated matching ruleset configuration, deterministic fingerprint and immutable ruleset snapshots |
| backend/app/reconciliation/status_calculator.py | Calculates per-track and consolidated reconciliation outcomes, source totals and status summaries |
| backend/app/reconciliation/engine.py | Integrates matching passes, independent reconciliation tracks, residual classification and consolidated summaries |

## Reconciliation Tests

| File | Purpose |
|---|---|
| backend/tests/test_reconciliation_rules.py | Matching schema validation, ruleset defaults, tolerance bounds, priority validation, immutability and snapshot integrity tests |


## Chapter 24 Additions - Exact Transaction Matching

| File | Purpose |
|---|---|
| backend/app/reconciliation/exact_match.py | Deterministic exact transaction ID and normalized reference matching with UTC date validation, currency, Decimal amount, configured date-window and evidence validation |
| backend/tests/test_exact_match.py | Exact matching tests covering transaction IDs, references, date windows, amounts, currencies, ruleset identity, deterministic results and UTC validation |

## Chapter 25Ã¢â‚¬â€œ26 Additions Ã¢â‚¬â€œ Reconciliation Matching

| File | Purpose |
|---|---|
| backend/app/reconciliation/fuzzy_match.py | Fuzzy transaction reference candidate matching using RapidFuzz, configured amount/date tolerances, deterministic candidate ordering and evidence |
| backend/app/reconciliation/aggregate_match.py | Explicit one-to-many and many-to-one candidate group evaluation using exact Decimal totals and evidence |
| backend/app/reconciliation/duplicate_detector.py | Deterministic business transaction fingerprinting and duplicate/reference-conflict classification |
| backend/app/reconciliation/missing_detector.py | Source-presence comparison and missing transaction classification |
| backend/app/reconciliation/discrepancy_detector.py | Deterministic discrepancy detection with evidence |
| backend/app/reconciliation/exception_classifier.py | Exception classification with severity, source evidence and lifecycle state |
| backend/tests/test_fuzzy_match.py | Fuzzy matching tests covering similarity, tolerances, ambiguous candidates, deterministic ordering and validation |
| backend/tests/test_aggregate_match.py | Aggregate matching tests covering group direction, Decimal totals, constraints and validation |
| backend/tests/test_duplicate_detector.py | Duplicate fingerprint, legitimate repeated payment and reference-conflict tests |
| backend/tests/test_missing_detector.py | Missing-side classification, source-pair validation and evidence tests |
| backend/tests/test_discrepancy_detector.py | Discrepancy detection and Decimal handling tests |
| backend/tests/test_exception_classifier.py | Exception taxonomy, severity, evidence and lifecycle tests |
| backend/tests/test_reconciliation_engine.py | Synthetic dual-track reconciliation integration tests |

### Dependency Addition

- `backend/pyproject.toml`: Added RapidFuzz runtime dependency (`rapidfuzz>=3.9,<4.0`).

### Chapter 25Ã¢â‚¬â€œ26 Notes

- Fuzzy and aggregate matching produce suggestions, not automatic financial confirmations.
- Aggregate matching evaluates explicitly supplied candidate groups; it does not generate all possible combinations.
- No API endpoints, database persistence or environment variables were added.


## Chapter 29 Additions - Reconciliation Engine

- Implemented independent BANK-LEDGER and GATEWAY-LEDGER reconciliation tracks.
- Each track maintains independent matching decisions and evidence.
- Shared ledger transactions are not double-counted in consolidated source totals.
- Integrated exact, tolerance, fuzzy and explicitly supplied aggregate candidate evaluation.
- Fuzzy and aggregate outcomes remain suggestions, not automatic confirmations.
- Integrated duplicate, missing and discrepancy handling for residual transactions.
- Reconciliation outcomes use source-qualified transaction keys.
- No HTTP endpoints, database persistence or environment variables were introduced.
- Focused Chapter 29 tests: 10 passed.
- Full backend test suite: 358 passed, 1 warning.


## Chapter 30 Additions - Audit Governance

| File | Purpose |
|---|---|
| backend/app/governance/__init__.py | Governance package exports |
| backend/app/governance/audit_logger.py | Audit logging service interface |
| backend/app/governance/audit_repository.py | Tenant-scoped transactional audit append, canonical hashing and chain verification |
| backend/tests/test_audit_chain.py | Audit append, concurrent sequence, chain verification and tamper-detection tests |

- Reuses the existing `audit_events` MongoDB collection and indexes.
- No new API endpoints, collections or environment variables were introduced.
- Full backend suite after Chapter 30: 362 passed, 1 warning.

## Chapter 31 Additions - Human Approval Workflow

| File | Purpose |
|---|---|
| `backend/app/models/approval.py` | Immutable human approval decision document |
| `backend/app/governance/approval_workflow.py` | Decision validation and request fingerprinting |
| `backend/app/schemas/review.py` | Review queue, detail and decision API schemas |
| `backend/app/services/review_service.py` | Tenant-scoped transactional review and approval service |
| `backend/app/api/v1/routers/reviews.py` | Human review API endpoints |
| `backend/tests/test_reviews.py` | Approval workflow, transaction, concurrency and idempotency tests |
| `backend/tests/test_review_api.py` | Review API authentication, permission and validation tests |

### Modified Existing Files

| File | Change |
|---|---|
| `backend/app/api/v1/router.py` | Registered the reviews router |
| `backend/app/governance/audit_logger.py` | Added transaction-session support for audit writes |
| `backend/app/governance/audit_repository.py` | Added caller-session support for atomic audit append |
| `backend/scripts/create_indexes.py` | Added the unique approval idempotency index |

- Reuses the existing MongoDB database and audit collection.
- Adds the `approvals` collection through the approval workflow.
- No new environment variables were introduced.
- Review decisions and audit writes participate in the same transaction.
- Focused Chapter 31 tests: 22 passed.

## Chapter 32 Additions ? LLM Gateway

| Path | Purpose | Chapter | Status |
|---|---|---:|---|
| backend/app/llm/__init__.py | LLM package exports | 32 | Implemented |
| backend/app/llm/exceptions.py | Provider error types | 32 | Implemented |
| backend/app/llm/gateway.py | Provider orchestration, timeout and fallback | 32 | Implemented |
| backend/app/llm/schemas.py | LLM request, response and usage schemas | 32 | Implemented |
| backend/app/llm/usage.py | Usage persistence | 32 | Implemented |
| backend/app/llm/providers/__init__.py | Provider exports | 32 | Implemented |
| backend/app/llm/providers/base.py | Provider interface | 32 | Implemented |
| backend/app/llm/providers/gemini.py | Gemini adapter | 32 | Implemented |
| backend/app/llm/providers/local.py | Local adapter | 32 | Implemented |
| backend/app/llm/providers/mock.py | Mock adapter | 32 | Implemented |
| backend/app/llm/providers/openai_compatible.py | OpenAI-compatible adapter | 32 | Implemented |
| backend/tests/test_llm_gateway.py | Gateway tests | 32 | Implemented |
| backend/tests/test_llm_usage.py | Usage tests | 32 | Implemented |
| backend/app/core/config.py | LLM configuration | 32 | Modified |
| backend/.env.example | Safe LLM configuration template | 32 | Modified |
| backend/pyproject.toml | HTTPX runtime dependency | 32 | Modified |
| backend/tests/test_models.py | Approval fixture update | 32 | Modified |

## Chapter 33 Additions - Prompt Registry and Structured Output

| File | Purpose |
|---|---|
| `backend/app/llm/prompt_registry.py` | Versioned prompt registration, lookup and validated template rendering |
| `backend/app/guardrails/__init__.py` | Guardrail package exports |
| `backend/app/guardrails/output_guards.py` | Strict Pydantic JSON output validation, bounded output and supplied-evidence ID checks |
| `backend/tests/test_llm_structured_output.py` | Prompt registry and structured-output validation tests |

- No new API endpoints, database collections or environment variables were introduced.
- Chapter 33 does not implement Chapter 34 input or prompt-injection guardrails.

## Chapter 34 Additions - Input and Prompt-Injection Guardrails

| File | Purpose |
|---|---|
| backend/app/guardrails/input_guards.py | Validates and serializes untrusted external text |
| backend/app/guardrails/prompt_injection.py | Detects common prompt-injection indicators |
| backend/app/guardrails/evidence_checker.py | Validates evidence references against supplied IDs |
| backend/app/guardrails/__init__.py | Exports Chapter 33 and Chapter 34 guardrail components |
| backend/tests/test_input_guardrails.py | Input, injection and evidence validation tests |
| backend/app/llm/schemas.py | Separates system policy from ordinary conversation messages |
| backend/app/llm/providers/gemini.py | Sends system policy separately through Gemini system instructions |
| backend/app/llm/providers/openai_compatible.py | Sends system policy separately from ordinary conversation messages |
| backend/tests/test_llm_security_boundary.py | Verifies provider payload separation and absence of tool-execution fields |
| backend/tests/test_llm_gateway.py | Extended with LLM security-boundary validation tests |

- No new API endpoints, database collections or environment variables were introduced.
- Prompt-injection detection uses deterministic patterns and does not guarantee detection of every possible attack.
## Chapter 35 Additions - Agent Base Class and Tool Permission Registry

| File | Purpose |
|---|---|
| `backend/app/agents/__init__.py` | Agent package exports |
| `backend/app/agents/base_agent.py` | Shared agent execution context, typed results, validation and timeout handling |
| `backend/app/agents/tool_registry.py` | Deny-by-default tool registry and per-agent permission enforcement |
| `backend/tests/test_agent_base.py` | Agent execution and tool permission tests |

- No API endpoints, database collections or environment variables were introduced.
- No new dependencies were introduced.

## Chapter 36 Additions - Data and Research Agents

| File | Purpose |
|---|---|
| `backend/app/agents/data_agent/__init__.py` | Data Agent package exports |
| `backend/app/agents/data_agent/schemas.py` | Data Agent input, quality finding and output schemas |
| `backend/app/agents/data_agent/agent.py` | Canonical transaction data quality inspection |
| `backend/app/agents/research_agent/__init__.py` | Research Agent package exports |
| `backend/app/agents/research_agent/schemas.py` | Research Agent input, evidence and output schemas |
| `backend/app/agents/research_agent/agent.py` | Tenant-scoped historical research orchestration |
| `backend/app/knowledge/__init__.py` | Knowledge package exports |
| `backend/app/knowledge/schemas.py` | Historical research query and result schemas |
| `backend/app/knowledge/research_service.py` | Tenant-scoped historical retrieval |
| `backend/app/knowledge/tool_setup.py` | Research tool registration and agent permissions |
| `backend/tests/test_data_agent.py` | Data Agent quality inspection tests |
| `backend/tests/test_research_agent.py` | Research Agent and tool permission tests |
| `backend/tests/test_research_knowledge_service.py` | Tenant filtering and current-job exclusion tests |

- No new API endpoints or database collections introduced.
- No new application environment variables introduced.
- `pytest-asyncio` installed as a development/test dependency for asynchronous tests.


## Chapter 37 Additions - Matching and Investigation Agents

| File | Purpose |
|---|---|
| backend/app/agents/matching_agent/__init__.py | Matching Agent package exports |
| backend/app/agents/matching_agent/schemas.py | Matching Agent schemas |
| backend/app/agents/matching_agent/agent.py | Deterministic engine delegation |
| backend/app/agents/investigation_agent/__init__.py | Investigation Agent package exports |
| backend/app/agents/investigation_agent/schemas.py | Investigation Agent schemas |
| backend/app/agents/investigation_agent/agent.py | Evidence-backed LLM investigation |
| backend/tests/test_matching_agent.py | Matching Agent tests |
| backend/tests/test_investigation_agent.py | Investigation Agent tests |

## Chapter 38 Additions - Risk and Validation Agents

| File | Purpose |
|---|---|
| backend/app/agents/risk_agent/__init__.py | Risk Agent package exports |
| backend/app/agents/risk_agent/schemas.py | Risk Agent input and output schemas |
| backend/app/agents/risk_agent/agent.py | Deterministic policy-based risk classification |
| backend/app/agents/validation_agent/__init__.py | Validation Agent package exports |
| backend/app/agents/validation_agent/schemas.py | Validation Agent input and output schemas |
| backend/app/agents/validation_agent/agent.py | Read-only evidence and result validation |
| backend/tests/test_risk_agent.py | Risk Agent policy and output tests |
| backend/tests/test_validation_agent.py | Validation Agent evidence and read-only tests |

- No new API endpoints or application environment variables introduced.
## Chapter 39 Additions - Reporting and Communication Agents

| File | Purpose |
|---|---|
| backend/app/agents/reporting_agent/__init__.py | Reporting Agent package exports |
| backend/app/agents/reporting_agent/schemas.py | Reporting input, verified figures and output schemas |
| backend/app/agents/reporting_agent/agent.py | Builds report datasets from verified aggregates and audit references |
| backend/app/agents/communication_agent/__init__.py | Communication Agent package exports |
| backend/app/agents/communication_agent/schemas.py | Communication request and output schemas |
| backend/app/agents/communication_agent/agent.py | Validates and queues approved communications |
| backend/app/agents/communication_agent/delivery_adapters.py | Notification delivery adapter registry |
| backend/app/agents/communication_agent/delivery_service.py | Leased notification delivery and outcome handling |
| backend/app/agents/communication_agent/notification_setup.py | Notification tool and outbox setup |
| backend/app/repositories/notification_outbox.py | Tenant-scoped, idempotent notification outbox with retry and lease handling |
| backend/tests/test_reporting_agent.py | Reporting Agent tests |
| backend/tests/test_communication_agent.py | Communication Agent tests |
| backend/tests/test_notification_outbox.py | Notification outbox tests |
| backend/tests/test_chapter39_delivery_integration.py | Reporting and delivery integration tests |

- Reporting figures are derived from verified aggregates; the agent does not perform financial calculations.
- Communication uses the approved notification outbox and registered delivery adapters.
- Notification delivery supports idempotency, lease ownership and bounded retries.
- No new API endpoints or application environment variables introduced.
## Chapter 43 Additions - Cost Tracking and Budgets

| File | Purpose |
|---|---|
| backend/app/cost/__init__.py | Cost tracking package exports |
| backend/app/cost/token_tracker.py | Tracks provider/model token usage, latency and estimated cost through the existing LLM usage recorder |
| backend/app/cost/cost_calculator.py | Calculates estimated provider/model costs using explicitly configured token rates and Decimal arithmetic |
| backend/app/cost/budget_manager.py | Tenant- and job-scoped LLM budget policies, spend checks and budget warning events |
| backend/app/models/llm_budget.py | MongoDB budget policy document model |
| backend/scripts/create_budget_indexes.py | Creates and verifies the tenant/job budget policy index |
| backend/tests/test_cost_tracking.py | Token tracking, cost calculation and budget enforcement tests |
| backend/tests/test_budget_persistence.py | Budget policy persistence and tenant/job scope tests |

### Modified Existing Files

| File | Change |
|---|---|
| backend/app/llm/gateway.py | Added optional token tracking and budget preflight enforcement while preserving existing gateway usage |
| backend/app/llm/__init__.py | Added lazy exports to avoid circular imports |
| backend/app/main.py | Initializes cost tracking, budget management and gateway integration during application lifespan |

### Chapter 43 Notes

- Cost values are estimates, not provider-billed amounts.
- Provider pricing must be explicitly configured; no real provider rates are invented or hardcoded.
- The mock provider uses an explicit zero-cost test configuration.
- Optional LLM calls are blocked when the configured budget is exhausted.
- Required LLM calls are not blocked by the optional-call budget check.
- Budget alert handling currently logs warning events; durable alert delivery is not implemented.
- No new HTTP endpoints or application environment variables were introduced.

