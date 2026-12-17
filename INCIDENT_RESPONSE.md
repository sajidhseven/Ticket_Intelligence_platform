# ResolveMind AI — Incident Response Agent (Phase 1)

This extends the existing AI Support Platform rather than replacing it. The old support dashboard, ticket investigation APIs, authentication and Gemini/ChromaDB pipeline remain available. The new incident module can run locally without a Gemini API key, a vector database index, a monitoring server or a GPU. Its default guidance is deterministic, explicitly labeled local guidance. Configure Hindsight for actual persistent retain, recall and reflect.

## Architecture

```mermaid
flowchart TD
  A[Manual incident / monitoring report / linked support ticket] --> B[React incident workspace]
  B --> C[FastAPI + JWT operator permissions]
  C --> D[(SQLAlchemy / SQLite incidents)]
  C --> E[Evidence and runbook retrieval]
  E --> F[Verified incident memory search]
  F --> G[Hindsight Recall and Reflect when configured]
  F --> H[Local verified history fallback]
  G --> I[Investigation recommendation]
  H --> I
  I --> J[Human validates actual root cause and repair]
  J --> K[Verified immutable post-mortem]
  K --> D
  K --> L[Hindsight Retain / retry]
  L --> G
```

The workflow never runs shell commands or claims a system has recovered based on AI output. The operator explicitly records the real outcome. Demo data and operational data are separated in local recall and Hindsight tags; current incident symptoms are matched with same-service post-mortems. Hindsight-generated facts/reflection are advisory historical context, not proof of the current root cause.

## Quick start: Windows PowerShell

Prerequisites: Python 3.11+, Node.js (compatible with the existing Vite version), npm. The repository was tested with Python 3.12 and Node 24. No GPU is needed for Phase 1.

Open the extracted project directory in VS Code. In Terminal 1:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Edit backend/.env. Replace JWT_SECRET_KEY with the generated secret; keep INCIDENT_USE_GEMINI=false, leave HINDSIGHT_API_URL blank for local mode. Do not put any API key in source code or commit .env. If PowerShell blocks activation, use .\.venv\Scripts\python.exe directly instead of changing global execution policy.

Create the operator (the existing public signup intentionally gives only viewer access):

```powershell
python provision_operator.py nithin --email nithin@example.com --role support_agent
python -m uvicorn main:app --host 127.0.0.1 --port 8001
```

Use an email appropriate for your local test account. The provisioning script prompts for a password for a new user. It can also promote an existing user with the matching username and email. The API documentation is at http://127.0.0.1:8001/docs.

In Terminal 2 (from the project root):

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173 (or the URL printed by Vite). Login with the local operator and click **Incident response**. The existing Dashboard and Tickets stay accessible. A support ticket's **Escalate to incident** button opens a linked incident form: enter sanitized symptoms and evidence, then create.

## Demo: demonstrate learning

1. Click **Try demo incident** / **New incident** > **Fill demo example**. Create the first checkout-api incident.
2. Click **Investigate with memory**. On a fresh database there is no matching past case.
3. Choose **Fill demo post-mortem**, inspect the synthetic evidence and confirm it explicitly. Close & retain the post-mortem. The first case is marked resolved and local_retained.
4. Create a second demo incident with the same checkout-api service and similar symptoms (the sample form makes this quick).
5. Click **Investigate without memory**. See generic guidance, then **Investigate with memory**. See the first incident, successful steps, failed attempts and runbook outcome. The comparison panel keeps the previous investigation during this browser session.
6. The source ID and reviewer identify the verified prior case. Do not claim measured production MTTR improvements from this synthetic scenario.

## Enable actual Hindsight memory (hackathon mode)

Create a dedicated **demo-only** Hindsight memory bank in your Hindsight server/cloud account, then edit backend/.env:

```dotenv
HINDSIGHT_API_URL=https://api.hindsight.vectorize.io
HINDSIGHT_API_KEY=replace-with-your-key
HINDSIGHT_BANK_ID=replace-with-your-dedicated-bank-id
INCIDENT_USE_GEMINI=false
```

If running a local Hindsight server, set the base URL to its reachable address (e.g. http://localhost:8888) and configure its key if required. Restart the backend after config changes. Select a previously verified incident and click **Sync to Hindsight** if it was recorded locally. Create another same-service demo incident and investigate with memory. The UI reports provider, recalled facts, reflection and sync failures. A successful retain uses a stable document ID and replacement semantics so retry does not append duplicate documents. The browser never receives the keys.

Hindsight client **1.3.2** is pinned and the retain/recall/reflect method signatures were verified against the installed SDK. Network calls are tested with mocks only; real Hindsight operation requires the user's working URL, dedicated bank and credentials. SDK documentation: https://hindsight.vectorize.io/1.1/sdks/python

Raw logs are omitted from Hindsight retain, but titles, symptoms and verified post-mortem content are transmitted when cloud memory is enabled. Only enter sanitized demo data; do not share secrets or confidential information. If you enable Gemini, its investigation input contains operator-supplied evidence and memory. Existing support ticket RAG still requires its own GEMINI_API_KEY and a working model/embedding configuration.

## Optional: Gemini incident reasoning

Set INCIDENT_USE_GEMINI=true and GEMINI_API_KEY to your key; choose a GEMINI_MODEL available to your account. Restart. The tool validates JSON output and falls back to local guidance if unavailable. Live Gemini calls have not been tested in this build.

## Main files

| File | Responsibility |
|---|---|
| backend/models/incident.py | Incident record, timestamps, investigation, post-mortem, memory status |
| backend/routes/incidents.py | Authenticated incident API, lifecycle, validation, verified sync |
| backend/services/incident_service.py | Evidence, runbook selection, troubleshooting recommendations |
| backend/services/incident_memory.py | Verified local history and Hindsight SDK adapter |
| backend/provision_operator.py | Local administrator/support operator provisioning |
| frontend/src/pages/Incidents.jsx | Incident workspace and memory-on/off comparison |
| frontend/src/pages/Incidents.css | Workspace styling |
| backend/tests/test_incidents.py | Local and mocked cloud integration tests |

## Endpoints

All incident endpoints require an active admin or support_agent JWT.
- GET /incidents: list and counters
- POST /incidents: create
- GET /incidents/{id}: retrieve
- POST /incidents/{id}/investigate: use_memory true/false
- POST /incidents/{id}/postmortem: finalize actual human-verified cause, steps, runbook outcome, failed attempts and recovery evidence
- POST /incidents/{id}/sync-memory: retry a confirmed outcome's memory sync

## Testing

Use a separate empty test database, never production. From backend:

```powershell
$env:JWT_SECRET_KEY = "local-test-secret-not-for-production"
$env:DATABASE_URL = "sqlite:///./test_incidents.db"
python -m pytest tests test_approval.py test_resolution.py -q
Remove-Item Env:DATABASE_URL
Remove-Item Env:JWT_SECRET_KEY
```

The old test_rag.py is a live Gemini/embedding integration script and is not included in the offline test command. In frontend, run npm.cmd run build. Existing frontend lint issues in Dashboard/TicketDetails are outside the new module.

## Scope and next steps

- The original ZIP contained environment files, Git history, SQLite data and vector cache. This derivative archive intentionally excludes those and generated dependencies to avoid exposing credentials and historical data. The original ZIP is unchanged. Rotate any real credentials previously shared in archive files.
- New incident tables are created automatically alongside existing support tables. Back up an existing DB before migrating. Copy a known safe original DB only if you intend to preserve its users and tickets, and set DATABASE_URL appropriately.
- This is a single-workspace hackathon MVP, not a production SaaS: live alert webhooks for Zabbix/Graylog, stronger tenant isolation, redaction, audit/retention controls, operational monitoring, and real recovery verification are future phases. Existing support resolution is a simulation; the incident workflow separately requires a recorded verification.
- Suggested Phase 2: authenticated, deduplicated monitoring webhook, service identity mappings, current metrics/log collection and testable alert-to-post-mortem workflow.
