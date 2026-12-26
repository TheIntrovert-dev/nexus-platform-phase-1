# NEXUS — Autonomous Business Operations Engine

Backend-only, API-first platform for business-event analysis, policy decisions, workflow orchestration, and auditable execution.

AI recommendations are strictly **advisory**. They never authorize payments, suspend accounts, or execute sensitive operations directly; deterministic policy authorization remains separate.

## Current State: Phase 3.1 — Deterministic Policy Evaluation Engine

Included:
- **Phase 1–2**: FastAPI application with versioned `/api/v1` routes, `X-Request-ID` middleware, provider-independent async `AIProvider` protocol, `OpenAIProvider` (`AsyncOpenAI`), deterministic `MockAIProvider`, prompt-injection-resistant prompts, strict Pydantic schemas, controlled retry logic, and safe error envelopes.
- **Phase 3.1**: Deterministic Policy Evaluation Engine (`app/services/policy_engine.py`), thread-safe in-memory policy store seeded with configurable sample policies (`app/services/policy_store.py`), strict condition/operator validation (`app/schemas/policy.py`), deterministic severity-first + priority conflict resolution, and `/api/v1/policies` endpoints.

Not included yet: PostgreSQL persistence, authentication/RBAC, Redis/queues, human approval workflows, action execution, or real third-party business integrations.

## Architecture

```text
app/
  api/
    router.py
    routes/
      health.py
      system.py
      intelligence.py
  core/
    config.py
    logging.py
  exceptions/
    ai_exceptions.py
  schemas/
    intelligence.py
  services/
    intelligence.py
    prompts/
      intelligence.py
    providers/
      base.py
      mock.py
      openai.py
  main.py
docs/
  PHASE_2_IMPLEMENTATION.md
  PHASE_2_PROGRESS.md
tests/
  unit/
  integration/
  test_health.py
  test_intelligence.py
```

## Installation (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Environment Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Default | Description |
| --- | --- | --- |
| `AI_PROVIDER` | `mock` | Active provider: `mock`, `openai`, or `groq` |
| `OPENAI_API_KEY` | _(empty)_ | Required when `AI_PROVIDER=openai` (never commit secrets) |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model identifier |
| `GROQ_API_KEY` | _(empty)_ | Required when `AI_PROVIDER=groq` (never commit secrets) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model identifier |
| `AI_TIMEOUT_SECONDS` | `30.0` | Per-request AI timeout (seconds) |
| `AI_MAX_RETRIES` | `2` | Max retries for retryable errors only |
| `AI_TEMPERATURE` | `0.0` | Sampling temperature (0.0–1.0) |
| `AI_MAX_PAYLOAD_BYTES` | `16384` | Max serialized payload size in bytes |

### Selecting the Mock Provider
```env
AI_PROVIDER=mock
```

### Configuring OpenAI
```env
AI_PROVIDER=openai
OPENAI_API_KEY=your-openai-api-key
OPENAI_MODEL=gpt-4o-mini
```

### Configuring Groq
```env
AI_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=openai/gpt-oss-120b
```

PowerShell (session-only env vars, without committing secrets):
```powershell
$env:AI_PROVIDER = "groq"
$env:GROQ_API_KEY = "your-groq-api-key"
$env:GROQ_MODEL = "openai/gpt-oss-120b"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

## Running the API

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI docs: http://127.0.0.1:8000/docs

## Endpoints

- `GET /api/v1/health` — Application liveness check.
- `GET /api/v1/system` — Application name, environment, and version.
- `GET /api/v1/intelligence/health` — Active AI provider readiness/configuration status.
- `GET /api/v1/intelligence/providers` — Lists available providers and active selection.
- `POST /api/v1/intelligence/analyze` — Analyzes a business event and returns validated structured intelligence.
- `GET /api/v1/policies` — Lists configured business policies.
- `GET /api/v1/policies/{policy_id}` — Retrieves a single policy by ID.
- `POST /api/v1/policies` — Creates a new validated policy in the policy store.
- `POST /api/v1/policies/evaluate` — Deterministically evaluates applicable policies against an event and optional validated analysis (never auto-executes actions).

### Example Request

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/v1/intelligence/analyze" `
  -H "Content-Type: application/json" `
  -d '{"event_id":"evt-001","event_type":"order.created","payload":{"amount":850000,"currency":"NGN","payment_status":"pending","customer_age_days":2}}'
```

### Example Response (mock provider)

```json
{
  "analysis_id": "2c8b2f8e-4e43-4f8b-9f1a-0c8e7d6f5a4b",
  "event_id": "evt-001",
  "event_type": "order.created",
  "classification": "order_activity",
  "risk_level": "critical",
  "risk_score": 85,
  "confidence_score": 0.88,
  "recommendation": "escalate",
  "explanation": {
    "classification": "Mapped event_type 'order.created' to 'order_activity'.",
    "risks": "3 advisory risk indicator(s) were detected using deterministic rules. These are not proof of fraud.",
    "recommendation": "Advisory action 'escalate' recommended for policy-gated review; no automated execution occurs.",
    "confidence": "Deterministic mock confidence reflects the number of recognized fields evaluated."
  },
  "identified_risks": [
    "High-value transaction amount exceeds threshold (500,000).",
    "Payment status is still pending settlement.",
    "Customer account is less than 7 days old."
  ],
  "supporting_evidence": [
    "Event type observed: order.created.",
    "Reported amount: 850000 NGN.",
    "payment_status is 'pending'.",
    "customer_age_days reported as 2."
  ],
  "provider": "mock",
  "model": "deterministic-rules-v1",
  "processing_time_ms": 0.12,
  "created_at": "2026-12-26T12:40:00Z"
}
```

## Verification

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
```

## Known Limitations

- Live OpenAI API calls are not executed in automated tests (mocked client responses are used instead).
- Analyses are returned synchronously per request and are not persisted to a database yet.
- No Anthropic or Gemini provider implementation exists yet, though the `AIProvider` protocol supports adding them cleanly.
- No API authentication or rate limiting is enforced on NEXUS endpoints yet.
- AI risk scores and recommendations are advisory indicators and must not be treated as proven fraud detection.
