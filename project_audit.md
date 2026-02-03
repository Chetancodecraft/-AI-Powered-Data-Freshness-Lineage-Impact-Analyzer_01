# Project Audit: Proactive SLA Intelligence Platform

## 1️⃣ Repository Overview
- **Project Name**: Proactive SLA Intelligence Platform
- **Purpose**: To provide a centralized "Control Plane" for heterogeneous data pipelines (Azure Data Factory, Databricks, Snowflake). It bridges the gap between raw execution logs and business-level SLA commitments using AI-powered diagnostics.
- **Project Type**: Full-stack Cloud-Native Backend (FastAPI) + CLI Discovery Tool.
- **Target Users**: Data Engineers, Platform Leads, and reliability (SRE) teams.
- **High-Level Architecture**: Follows a **Stateless Control Plane** pattern. It ingests events, evaluates them against a metadata registry, and uses a Lineage Graph to propagate impact.

---

## 2️⃣ Full Repository Structure

| Path | Responsibility | Category |
| :--- | :--- | :--- |
| `/app` | Main application package | Core |
| `  /api` | REST controllers (FastAPI routers). Maps HTTP methods to service logic. | Entry Point |
| `    /events.py` | Ingests status webhooks from ADF/Databricks. | - |
| `    /alerts.py` | Serves RCA results and impact summaries. | - |
| `  /core` | Global configuration and shared client singletons. | Foundation |
| `    /config.py` | Environment variable validation and settings class. | - |
| `    /cloud_clients.py` | Thread-safe singletons for Azure, Databricks, and OpenAI SDKs. | - |
| `  /models` | Data layer (SQLAlchemy). Defines the physical storage schema. | Core |
| `    /asset.py` | Tracks Pipelines, Tables, and Clusters. | - |
| `    /lineage.py` | Maps directed edges between assets. | - |
| `    /event.py` | Stores run logs and raw JSON metadata. | - |
| `  /services` | Business Logic layer. The "Engines" of the platform. | Core |
| `    /evaluator.py` | Logic to detect SLA breaches (Time/Status). | - |
| `    /impact_analyzer.py` | Lineage graph traversal algorithm. | - |
| `    /rca/rca_engine.py` | AI prompt engineering and diagnostic logic. | - |
| `    /cloud_fetcher.py` | Real-time SDK integration for deep-drill discovery. | - |
| `discovery_cli.py` | Direct-to-terminal tool for real-time cloud inspection. | Entry Point |
| `seed_master.py` | Master data loader for the platform registry | Optional |
| `platform.db` | Local SQLite database for demonstration | Supporting |
| `.env` | Environment configuration and credentials | Core |
| `requirements.txt` | Python dependency manifest | Core |

---

## 3️⃣ Folder & File Relationships

### Call Flow (Logic Propagation)
1. **API Layer (`/api/events.py`)** receives an event.
2. It interacts with the **Repository/Database Layer (`/models`)** to persist raw logs.
3. It triggers the **SLA Evaluator (`/services/evaluator.py`)**.
4. If a breach is found, the **Impact Analyzer (`/services/impact_analyzer.py`)** queries the **Lineage Models** to find downstream victims.
5. Finally, the **RCA Engine (`/services/rca/rca_engine.py`)** calls the **Cloud Clients (`/core/cloud_clients.py`)** to fetch external logs and sends them to **Azure OpenAI**.

### Dependency Direction
`API Endpoints` → `Services (Logic)` → `Models (Data)` → `Core (Config/Clients)`.

---

## 4️⃣ Code Execution Flow

### Startup Lifecycle
1. **Entry Point**: `uvicorn app.main:app` runs.
2. **Initialization**: 
   - `validate_config()` checks `.env` for missing keys.
   - `Base.metadata.create_all()` ensures SQLite tables are present.
   - `CloudClients.verify_connections()` performs "soft-handshake" calls to ADF and Databricks.
3. **Runtime**: FastAPI listens for events or CLI requests.

### Event Processing Flow
`Raw Source (ADF/Databricks)` → `FastAPI Endpoint` → `Asset Lookup` → `SLA Check` → `Downstream Impact Walk` → `AI Root Cause Generation` → `Database Storage`.

---

## 5️⃣ Technical Stack
- **FastAPI**: Chosen for its high performance and native async support for I/O-bound cloud calls.
- **SQLAlchemy + SQLite**: Provides a robust ORM with zero-config local storage for the tech demo.
- **Pydantic**: Ensures strict type-safety for incoming JSON payloads from cloud webhooks.
- **Azure OpenAI (GPT-4o)**: Used for high-reasoning RCA and remediation code generation.
- **Databricks/Azure SDKs**: Native integration for deep workspace inspection.

---

## 6️⃣ Core Functionality Breakdown

| Feature | Location | Key Component | Logic |
| :--- | :--- | :--- | :--- |
| **SLA Evaluation** | `/services/evaluator.py` | `StatelessEvaluator` | Compares `event_time` vs `expected_end_time`. |
| **Lineage Impact** | `/services/impact_analyzer.py` | `ImpactAnalyzer` | Recursive BFS walk through the Lineage Graph. |
| **AI RCA** | `/services/rca/rca_engine.py` | `RCAEngine` | Merges platform context + cloud logs in an LLM prompt. |
| **Cloud Discovery**| `discovery_cli.py` | `CloudFetcherService` | Real-time querying of Job Runs and Notebook paths. |

---

## 7️⃣ Configuration & Environment
- **`.env`**: Central source of truth for Cloud SPIs, Workspace URLs, and AI keys.
- **`app/core/config.py`**: Uses `pydantic-settings` to load, type-cast, and validate every environment variable at boot time.
- **Secret Handling**: Credentials remain in `.env` and are never committed to the repository (standard `.gitignore` practice).

---

## 8️⃣ Current Code Status (The Audit)

### ✅ Implemented
- **Metadata Registry**: Full CRUD for Assets and Lineage.
- **SLA Policy Engine**: Stateless evaluation of data freshness vs. business commitments.
- **Lineage Discovery [REAL]**: High-fidelity inspection of Databricks Unity Catalog and ADF pipelines (no simulations).
- **AI RCA (Cost-Optimized)**: Context-aware diagnostics using Azure OpenAI with "Smart Risk Triage" to save tokens on low-priority pipelines.
- **Production Alerting [REPORT_READY]**: Finalized incident JSON schema with Teams Adaptive Card integration for Finance/Gold assets.
- **Discovery CLI**: Deep-drill notebook extraction and terminal mapping.

- **Production-Grade Auth**: Currently assumes internal-only access (no JWT/Auth0 layer).
- **Persistent Lineage Cache**: Large graphs should be cached in Redis for high-frequency event ingestion.

---

## 9️⃣ Code Quality Review
- **Architecture**: **9/10**. Clean, layered structure. Easy to swap SQLite for Postgres.
- **Modularity**: **High**. Services are thin and single-purpose.
- **Naming**: Consistent camelCase for JSON and snake_case for Python.
- **Scalability**: Optimized for horizontal scaling (stateless API).

---

## 🔟 How to Extend
1. **Next Feature**: Add a **Forecasting Service** that uses Historical Events to predict SLA breaches *before* they happen (using ARIMA or Prophet).
2. **Improvement**: Implement **Batch Event Ingestion** to handle thousands of Databricks tasks per minute.
3. **Security**: Add **RBAC** (Role Based Access Control) so only Finance leads can see Finance RCA reports.
