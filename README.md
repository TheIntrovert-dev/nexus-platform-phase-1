# NEXUS — Autonomous Business Operations Engine

**An API-first backend system for intelligent business event analysis, deterministic policy evaluation, and AI-assisted operational decision support.**

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/Framework-FastAPI-009688)](https://fastapi.tiangolo.com/)
[![Deployment](https://img.shields.io/badge/Deployment-Render-purple)](https://render.com/)

## Live Application

- **Production API:** https://nexus-platform-phase-1.onrender.com
- **Interactive API Documentation:** https://nexus-platform-phase-1.onrender.com/docs
- **Health Check:** https://nexus-platform-phase-1.onrender.com/api/v1/health

## Overview

NEXUS is a backend engineering project designed to explore how business systems can process operational events, evaluate them against deterministic policies, and use AI to provide structured decision support.

The system separates policy evaluation from AI-generated recommendations. AI is advisory and does not independently execute sensitive business operations.

## Key Engineering Areas

- REST API development with FastAPI.
- API versioning and structured request validation.
- AI provider integration architecture.
- Configurable AI provider selection.
- Deterministic policy evaluation.
- Structured business event analysis.
- Error handling and API health monitoring.
- Production deployment using Render.

## Architecture

The system is organized around these responsibilities:

1. **API Layer:** Receives and validates business event requests.
2. **Intelligence Layer:** Coordinates analysis and AI-assisted recommendations.
3. **Policy Layer:** Applies deterministic business rules.
4. **Provider Layer:** Handles supported AI provider integrations.
5. **Response Layer:** Returns structured analysis results.

See `docs/architecture.md` for the detailed architecture.

## Main API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Application health check |
| POST | `/api/v1/intelligence/analyze` | Analyze a business event |
| GET | `/docs` | Interactive API documentation |

Check the live Swagger documentation for the complete endpoint list and request schemas.

## Example Request

`POST /api/v1/intelligence/analyze`

```json
{
  "event_id": "nexus-production-001",
  "event_type": "order.created",
  "payload": {
    "amount": 850000,
    "currency": "NGN",
    "status": "pending",
    "customer_type": "enterprise"
  }
}
```

## Run Locally

### Requirements

- Python 3.11+
- pip

### Installation

```bash
git clone https://github.com/TheIntrovert-dev/nexus-platform-phase-1.git

cd nexus-platform-phase-1

python -m venv .venv
```

Activate the environment:

**Windows**

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file from `.env.example`, then configure the required variables and provider credentials.

Start the application:

```bash
uvicorn app.main:app --reload
```

Open:

`http://127.0.0.1:8000/docs`

## Configuration

Configuration is managed through environment variables.

See `.env.example` for the variables supported by this project.

Never commit API keys, passwords, tokens, or production credentials.

## Deployment

The application is deployed on Render using:

- Python runtime
- `pip install -r requirements.txt`
- Uvicorn application server
- Render-provided `$PORT`
- `/api/v1/health` health-check endpoint

## Engineering Considerations

NEXUS explores the separation of deterministic business policies and probabilistic AI recommendations.

The AI component is designed for advisory use. Sensitive operational decisions should remain subject to deterministic rules and appropriate authorization.

## Project Status

The API is deployed and its application health endpoint is responding successfully.

AI-provider behavior and individual business-analysis scenarios should be verified through the live API before being considered fully validated.

## Author

**Awopejo Samuel Opemipo**

Backend & AI Engineer  
GitHub: https://github.com/TheIntrovert-dev

---

*Built as a practical exploration of backend architecture, API engineering, AI integration, and business decision-support systems.*
