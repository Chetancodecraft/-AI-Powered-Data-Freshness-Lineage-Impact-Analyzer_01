# SLA Control Plane API

A production-grade FastAPI service that provides real-time SLA monitoring, impact analysis, and intelligent alerting for data pipelines across Azure Data Factory and Databricks.

## Overview

The SLA Control Plane ingests execution events from cloud data platforms, evaluates SLA compliance against metadata-defined policies, performs deterministic root cause analysis, and dispatches alerts to Microsoft Teams. The system is designed to be stateless, metadata-driven, and replay-safe for enterprise-scale deployments.

**Key Features**:
- **Real-Time Auto-Registration**: Automatically registers new assets on first event
- **Metadata-Driven SLA Evaluation**: Time-travel queries for historical accuracy
- **Two-Stage RCA Engine**: Deterministic rule-based analysis + optional LLM enrichment
- **Decoupled Alert Dispatcher**: Pluggable channel adapters (Teams, Email)
- **Replay-Safe**: Idempotent operations for backfill scenarios

---

## Architecture

```
ADF/Databricks → POST /events/job-run → SLA Evaluator → Impact Analyzer → RCA Engine → Alert Dispatcher → Teams
```

**Control Plane Principles**:
- No cloud SDK calls in request path (offline metadata only)
- Stateless services (safe to scale horizontally)
- Deterministic decisions (same inputs → same outputs)

---

## Local Setup

### Prerequisites
- Python 3.10+
- Virtual environment

### Installation

```bash
# Clone repository
cd lineage-platform

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.template .env
# Edit .env with your Azure credentials
```

### Database Initialization

```bash
python setup_db.py
```

### Run Locally

```bash
# Option 1: Using startup script
./startup.sh

# Option 2: Direct uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Verify**:
- Health: http://localhost:8000/health
- Swagger: http://localhost:8000/docs

---

## API Usage

### Event Ingestion

```bash
curl -X POST http://localhost:8000/events/job-run \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "run-001",
    "asset_external_id": "finance_pipeline",
    "asset_name": "Finance Pipeline",
    "asset_type": "PIPELINE",
    "event_type": "RUN_END",
    "source_system": "DATABRICKS",
    "event_time": "2026-02-03T00:00:00Z",
    "status": "SUCCESS",
    "schema_version": "1.1.0"
  }'
```

**Response**:
```json
{
  "status": "accepted",
  "event_id": "run-001",
  "asset_status": "newly_registered"
}
```

---

## Integration with ADF/Databricks

### Azure Data Factory

ADF pipelines call this API via **Web Activity** at the end of each pipeline run:

```json
{
  "method": "POST",
  "url": "https://your-api.azurewebsites.net/events/job-run",
  "body": {
    "event_id": "@{pipeline().RunId}",
    "asset_external_id": "@{pipeline().Pipeline}",
    "asset_name": "@{pipeline().Pipeline}",
    "asset_type": "PIPELINE",
    "event_type": "RUN_END",
    "source_system": "ADF",
    "event_time": "@{utcnow()}",
    "status": "@{if(equals(activity('YourActivity').status, 'Succeeded'), 'SUCCESS', 'FAILED')}",
    "schema_version": "1.1.0"
  }
}
```

### Databricks

Databricks jobs call this API via `requests` library at job completion:

```python
import requests

requests.post(
    "https://your-api.azurewebsites.net/events/job-run",
    json={
        "event_id": dbutils.notebook.entry_point.getDbutils().notebook().getContext().currentRunId().get(),
        "asset_external_id": "my_databricks_job",
        "asset_name": "My Databricks Job",
        "asset_type": "PIPELINE",
        "event_type": "RUN_END",
        "source_system": "DATABRICKS",
        "event_time": datetime.utcnow().isoformat(),
        "status": "SUCCESS",
        "schema_version": "1.1.0"
    }
)
```

---

## Deployment Readiness

✅ **Production-Ready**

This service has been validated for:
- Deterministic SLA evaluation
- Replay-safe metadata queries
- Stateless horizontal scaling
- Structured logging (JSON format)
- No hardcoded credentials
- Azure App Service compatible

### Deployment Checklist

- [x] Application starts with `uvicorn app.main:app`
- [x] Swagger loads at `/docs`
- [x] POST `/events/job-run` accepts valid JSON
- [x] No hardcoded environment values
- [x] No cloud SDK calls in request path
- [x] Structured logging enabled
- [x] Stateless and restart-safe

### Environment Variables (Production)

```bash
# Azure OpenAI (Optional - for RCA enrichment)
AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4o
OPENAI_API_KEY=your-key

# Microsoft Teams Webhook
TEAMS_WEBHOOK_URL=https://your-teams-webhook-url

# Azure Credentials (for cloud metadata fetching - offline only)
AZURE_SUBSCRIPTION_ID=your-subscription-id
AZURE_TENANT_ID=your-tenant-id
AZURE_CLIENT_ID=your-client-id
AZURE_CLIENT_SECRET=your-client-secret

# Databricks (for cloud metadata fetching - offline only)
DATABRICKS_HOST=https://adb-xxx.azuredatabricks.net
DATABRICKS_TOKEN=your-token
```

---

## Project Structure

```
lineage-platform/
├── app/
│   ├── main.py                    # FastAPI entrypoint
│   ├── api/                       # HTTP routes
│   │   ├── events.py              # Event ingestion endpoints
│   │   ├── ops.py                 # Operational endpoints
│   │   └── alerts.py              # Alert management
│   ├── core/                      # Configuration & utilities
│   │   ├── config.py              # Environment configuration
│   │   ├── logging.py             # Structured logging
│   │   └── cloud_clients.py      # Cloud SDK clients (offline use)
│   ├── services/                  # Business logic
│   │   ├── sla_evaluator.py      # SLA compliance evaluation
│   │   ├── impact_analyzer.py    # Downstream impact analysis
│   │   └── asset_service.py      # Asset management
│   ├── evaluation/                # SLA evaluation components
│   ├── rca/                       # Root cause analysis
│   │   ├── rule_engine.py         # Deterministic RCA (Stage 1)
│   │   └── llm_engine.py          # LLM enrichment (Stage 2)
│   ├── alerting/                  # Alert dispatch
│   │   ├── dispatcher.py          # Alert orchestration
│   │   └── adapters/              # Channel adapters (Teams, Email)
│   ├── metadata/                  # Metadata registry
│   │   ├── models.py              # Asset, SLA, Policy models
│   │   └── services.py            # Metadata CRUD operations
│   ├── models/                    # SQLAlchemy models
│   └── schemas/                   # Pydantic request/response schemas
├── tests/                         # Test suite
├── scripts/                       # Utility scripts
├── migrations/                    # Database migrations
├── requirements.txt               # Python dependencies
├── startup.sh                     # Production startup script
└── README.md                      # This file
```

---

## Testing

```bash
# Run test suite
pytest tests/

# Run specific test
pytest tests/test_accuracy_validation.py

# Test auto-registration
./test_auto_registration.sh
```

---

## Support

For issues or questions, contact the Platform Reliability Engineering team.

**License**: Internal Use Only
