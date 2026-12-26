# NEXUS — Autonomous Business Operations Engine

**An AI-powered, backend-only platform for business intelligence, risk assessment, deterministic policy decisions, and future workflow orchestration.**

NEXUS transforms business events into structured intelligence, evaluates business policies, and provides actionable recommendations through an API-first architecture.

AI recommendations are strictly **advisory**. They never independently authorize payments, suspend accounts, or execute sensitive operations. Deterministic policy authorization and human oversight remain separate from AI analysis.

---

## Current Development Status

**Current milestone: Phase 3.1 — Deterministic Policy Evaluation Engine**

| Component | Status |
|---|---|
| FastAPI backend foundation | Complete |
| AI intelligence engine | Complete |
| Groq live AI integration | Verified |
| OpenAI provider integration | Implemented |
| Mock AI provider | Complete |
| Strict AI response validation | Complete |
| Deterministic policy engine | Complete |
| In-memory policy storage | Implemented |
| Authentication & RBAC | Planned |
| PostgreSQL persistence | Planned |
| Human approval workflows | Planned |
| Background job processing | Planned |
| Controlled action execution | Planned |
| Third-party integrations | Planned |

## Core Capabilities

### 1. AI Intelligence Engine
- Processes structured business events.
- Classifies incoming events.
- Identifies potential operational and financial risks.
- Generates recommendations and explanations.
- Returns structured, validated AI responses.

### 2. AI Provider Architecture
- Provider-independent asynchronous AI interface.
- Groq integration using the OpenAI-compatible API.
- OpenAI provider implementation.
- Deterministic mock provider for testing.
- Centralized provider configuration and error handling.

### 3. Risk Assessment
- Risk levels and numerical risk scores.
- Confidence scores.
- Identified risk indicators.
- Supporting evidence.
- Advisory recommendations.

### 4. Deterministic Policy Engine
- Configurable business policies.
- Allowlisted conditions and operators.
- Deterministic policy evaluation.
- Severity-first conflict resolution.
- Explicit priority handling.
- Safe default when no policy matches.
- No dynamic code execution or automatic sensitive actions.

### 5. Backend Reliability
- Pydantic schema validation.
- Controlled retry handling.
- Request ID tracking.
- Structured error responses.
- Payload size restrictions.
- Automated unit and integration tests.

---

## Architecture

```text
NEXUS/
│
├── app/
│   ├── api/
│   │   ├── routes/
│   │   │   ├── health.py
│   │   │   ├── system.py
│   │   │   ├── intelligence.py
│   │   │   └── policies.py
│   │   └── router.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   └── logging.py
│   │
│   ├── exceptions/
│   │   └── ai_exceptions.py
│   │
│   ├── schemas/
│   │   ├── intelligence.py
│   │   └── policy.py
│   │
│   ├── services/
│   │   ├── intelligence.py
│   │   ├── policy_engine.py
│   │   ├── policy_store.py
│   │   ├── prompts/
│   │   │   └── intelligence.py
│   │   └── providers/
│   │       ├── base.py
│   │       ├── mock.py
│   │       ├── openai.py
│   │       └── groq.py
│   │
│   └── main.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── conftest.py
│   └── test_health.py
│
├── docs/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

*Architecture reflects the implemented project structure; additional modules may be introduced as development progresses.*

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FastAPI | REST API framework |
| Pydantic | Data validation and schemas |
| Groq | Live AI inference |
| OpenAI SDK | AI provider integration |
| Pytest | Automated testing |
| Ruff | Linting and formatting |
| Uvicorn | ASGI application server |

---

## Getting Started

### Prerequisites

- Python 3.11 or compatible version supported by project dependencies.
- Git.
- PowerShell (Windows).
- Groq API key for live AI analysis.

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/nexus-platform.git
cd nexus-platform
```

### 2. Create a Virtual Environment

```powershell
py -3.11 -m venv .venv
```

### 3. Activate the Environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Configure your local `.env` file:

```env
AI_PROVIDER=groq
GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=openai/gpt-oss-120b
```

**Security:** Never commit `.env` or expose API keys in source code, screenshots, or public repositories.

### 6. Start the Server

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 7. Access API Documentation

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

---

## API Endpoints

### Intelligence

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/intelligence/health` | AI provider health |
| GET | `/api/v1/intelligence/providers` | Available AI providers |
| POST | `/api/v1/intelligence/analyze` | Analyze a business event |

### Policy Engine

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/policies` | List policies |
| GET | `/api/v1/policies/{policy_id}` | Retrieve a policy |
| POST | `/api/v1/policies` | Create a policy |
| POST | `/api/v1/policies/evaluate` | Evaluate applicable policies |

### System

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health` | Application health |
| GET | `/api/v1/system` | System information |

---

## Example: Business Event Analysis

### Request

```json
{
  "event_id": "nexus-live-001",
  "event_type": "order.created",
  "payload": {
    "amount": 850000,
    "currency": "NGN",
    "payment_status": "pending",
    "customer_age_days": 2
  }
}
```

### Example Live AI Response

```json
{
  "event_id": "nexus-live-001",
  "classification": "order_activity",
  "risk_level": "high",
  "risk_score": 80,
  "confidence_score": 0.92,
  "recommendation": "manual_review",
  "identified_risks": [
    "large_amount",
    "new_customer",
    "pending_payment"
  ],
  "provider": "groq",
  "model": "openai/gpt-oss-120b"
}
```

*Illustrative excerpt from a successfully tested live response. AI assessments are not proof of fraud or guarantees of prediction accuracy.*

---

## Testing and Code Quality

NEXUS includes automated unit and integration tests.

Run tests:

```powershell
python -m pytest -q
```

Run linting:

```powershell
python -m ruff check .
```

Check formatting:

```powershell
python -m ruff format --check .
```

**Latest reported verification:**
- 65 tests passed.
- Ruff checks passed.
- 48 files passed formatting checks.
- Live Groq integration successfully verified.

Automated tests use the mock provider and isolated configuration to avoid unintended live API calls.

---

## Security Principles

NEXUS is designed around the following principles:

- AI output is untrusted until validated.
- AI recommendations cannot authorize sensitive actions.
- Policy evaluation is deterministic.
- Business rules use explicit condition and operator allowlists.
- Prompt injection defenses protect AI analysis.
- Sensitive configuration is managed through environment variables.
- Request tracking supports operational traceability.
- Human authorization will govern sensitive execution workflows.

---

## Current Limitations

- Policy definitions are stored in memory and reset when the application restarts.
- Authentication and role-based access control are not implemented yet.
- PostgreSQL persistence is not implemented yet.
- Redis and background workers are not implemented yet.
- Human approval workflows are not implemented yet.
- Actual third-party business actions and integrations are not implemented yet.

These are planned development areas, not existing capabilities.

---

## Development Roadmap

| Phase | Objective | Status |
|---|---|---|
| Phase 1 | Backend Foundation | Complete |
| Phase 2 | AI Intelligence Engine | Complete |
| Phase 2.5 | Live Groq Integration | Verified |
| Phase 3.1 | Deterministic Policy Engine | Complete |
| Phase 3.2 | Authentication & RBAC | Planned |
| Phase 3.3 | Human Approval Workflows | Planned |
| Phase 3.4 | PostgreSQL Persistence & Audit | Planned |
| Phase 4 | Workflow Orchestration | Planned |
| Phase 5 | Background Processing & Redis | Planned |
| Phase 6 | Controlled Action Execution | Planned |
| Phase 7 | External Business Integrations | Planned |
| Phase 8 | Observability, Reliability & Scaling | Planned |

---

## Project Philosophy

**Intelligence without control is dangerous. Automation without accountability is unreliable.**

NEXUS is being developed around the separation of AI intelligence, deterministic authorization, human oversight, and auditable execution.

The long-term objective is to build an extensible business operations engine capable of helping organizations understand events, make controlled decisions, and orchestrate reliable workflows.

---

## License

License information will be added before public distribution.

**NEXUS — Intelligence. Decisions. Controlled Execution.**
