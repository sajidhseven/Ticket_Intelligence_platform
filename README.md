# ResolveMind AI — Memory-Powered Incident Response Agent

**Resolve faster. Remember every incident.**

ResolveMind AI is a memory-aware incident response and customer support platform that turns verified incident post-mortems into reusable operational knowledge. It automatically processes monitoring alerts, investigates reported problems, retrieves relevant historical incidents through **Hindsight**, and recommends diagnostic and recovery steps for human review.

This is a functional, local-first hackathon MVP.

---

## 1. Problem statement

When a production service fails, engineers often spend valuable time searching through logs, previous tickets, runbooks, and post-mortems. Relevant information can be fragmented, and teams may repeat unsuccessful troubleshooting steps when similar incidents reoccur.

**How can an incident response agent learn from verified historical outcomes and make that experience useful during future investigations?**

ResolveMind AI addresses this by combining automated incident intake with persistent memory and a human-verified learning loop.

## 2. Solution

The platform receives a monitoring alert or a manually reported incident, identifies relevant operational evidence, and retrieves similar verified incidents. It presents a root-cause hypothesis, suggested troubleshooting steps, runbook references, and validation checks.

After an engineer confirms the actual cause and verifies the outcome, the platform retains a sanitized post-mortem. Future investigations can reuse this knowledge, including which fixes worked, which attempts failed, and how recovery was validated.

The agent **recommends** actions. It does not independently execute infrastructure changes or declare recovery.

## 3. Key features

| Feature | Description |
| --- | --- |
| Automated incident intake | Process normalized alerts through an authenticated webhook and automatically create and investigate incidents. |
| Synthetic alert simulator | Demonstrate alert ingestion and investigation without affecting live infrastructure. |
| Duplicate alert detection | Reuse the existing incident for repeated deliveries of the same origin and event ID. |
| Hindsight persistent memory | Retain verified post-mortems, recall historical facts, and reflect on previous lessons. |
| Memory comparison | Investigate the same incident with and without memory to show the difference in historical context. |
| Runbook-aware investigation | Retrieve relevant troubleshooting runbooks, suggest diagnostic checks, and distinguish hypotheses from confirmed facts. |
| Human-verified post-mortems | Record confirmed causes, successful resolution steps, failed attempts, runbook outcomes, recovery evidence, and prevention lessons. |
| Local memory fallback | Preserve and retrieve verified local incident history when Cloud memory is not configured or recall is unavailable. |
| Administration and RBAC | JWT authentication, role-based permissions, user management, and administrative audit records. |
| Support ticket management | Retain the existing customer support, ticket investigation, and approval workflows. |
| Incident analytics | Display open and resolved incidents, retained memories, Hindsight sync status, duplicate deliveries, and mean time to closure for non-demo records. |

## 4. System architecture

```mermaid
flowchart TD
    A["Monitoring webhook / synthetic alert"] --> B["FastAPI alert intake"]
    M["Manual incident report"] --> C["Incident record"]
    B --> D{"Duplicate event?"}
    D -- Yes --> E["Return existing incident"]
    D -- No --> C
    C --> F["Investigation service"]
    F --> G["Operational evidence and runbooks"]
    F --> H["SQLite verified history"]
    F --> I["Hindsight Recall and Reflect"]
    G --> J["Hypothesis and recommended steps"]
    H --> J
    I --> J
    J --> K["React dashboard"]
    K --> L["Human validation and verified post-mortem"]
    L --> H
    L --> N["Hindsight Retain"]
    N -. "Reusable knowledge" .-> I
```

### Architecture overview

- **Frontend:** React + Vite, with a production build included in the distribution.
- **Backend:** FastAPI REST endpoints, authentication, incident processing, alert deduplication, and administration.
- **Persistence:** SQLite through SQLAlchemy for users, tickets, incidents, alert deliveries, and verified post-mortems.
- **Memory layer:** Hindsight Cloud, with a labeled local verified-history fallback.
- **Investigation layer:** Deterministic runbook-aware guidance by default; optional Gemini-powered incident guidance when configured.
- **Deployment:** A single loopback-only server serves both frontend and API for the local hackathon demonstration.

## 5. How Hindsight is used

Hindsight is central to the project's persistent learning workflow, not merely a chat interface.

| Operation | Purpose |
| --- | --- |
| **Retain** | Store an engineer-verified and sanitized incident post-mortem, including confirmed cause, successful/failed steps, runbook outcome, recovery evidence, and preventive lessons. |
| **Recall** | Retrieve relevant historical facts for the affected service and reported symptoms. |
| **Reflect** | Synthesize lessons from retrieved memories, including previous failed attempts and relevant incident references when available. |

### Learning workflow

1. An alert or incident is reported.
2. The investigation retrieves relevant verified local post-mortems and Hindsight facts, when configured.
3. The agent presents a candidate root cause, suggested actions, and validation checks.
4. An engineer validates the repair and records the actual outcome.
5. The verified post-mortem is saved locally and synchronized to Hindsight.
6. A future incident can retrieve this retained experience.

The Cloud memory records are tagged with the affected service and source category, so synthetic demo history is separated from operational history during recall. Stable document IDs support repeatable post-mortem syncing. Failed syncs remain visible and can be retried; the application does not silently mark them as successful.

Historical similarity is not proof that the same cause applies to a current incident. Human validation remains mandatory.

## 6. Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, Axios |
| API and backend | Python, FastAPI, Uvicorn, Pydantic |
| Local database | SQLite, SQLAlchemy |
| Authentication | JWT, bcrypt, role-based access control |
| Persistent agent memory | Hindsight Python SDK — Retain, Recall, Reflect |
| Investigation | Runbook-aware deterministic guidance; optional Google Gemini |
| Existing ticket knowledge retrieval | ChromaDB and retrieval-augmented generation |
| Alert ingestion | REST API, authenticated webhooks |
| Testing | pytest, FastAPI TestClient |

## 7. Quick start — Windows

### Prerequisites

- Python 3.10 or later (3.11 or 3.12 recommended).
- Internet access for first-time dependency installation and optional Cloud API requests.
- A valid **Hindsight Cloud** API key if Cloud memory is required.

Node.js is **not required** to run the included production frontend.

### Run the application

1. Extract the complete ZIP to a new directory.
2. Open the extracted `ResolveMind-AI` directory.
3. Double-click **`START.bat`**, or run:

   ```powershell
   python start.py
   ```

4. Open the URL printed in the terminal. The default is:

   - Dashboard: http://127.0.0.1:8010
   - Incident response: http://127.0.0.1:8010/incidents
   - Interactive API docs: http://127.0.0.1:8010/api/docs

5. Log in. On a clean installation, the launcher prints a randomly generated local admin password once. If upgrading from a supported prior installation, existing accounts can be imported.

The launcher detects an existing Phase 2 installation in standard locations, when present, and copies its SQLite history and configuration without modifying the original database. It can reuse an existing compatible virtual environment. For a fresh installation without importing existing data:

```powershell
python start.py --no-import
```

For additional setup, data import, port selection, and password recovery, see [START_HERE.md](START_HERE.md) and [ADMIN_AND_LOGIN.md](ADMIN_AND_LOGIN.md).

Keep the terminal open while running the application. Use **Ctrl+C** to stop it.

### Configure Hindsight Cloud

The launcher creates `backend/.env` if it does not already exist. For Cloud memory, configure these settings in the backend file:

```env
HINDSIGHT_API_URL=https://api.hindsight.ai
HINDSIGHT_API_KEY=YOUR_HINDSIGHT_CLOUD_API_KEY
HINDSIGHT_BANK_ID=resolvemind-incidents-demo
```

Use a Cloud memory key, not an inference-only key. Restart the application after configuration changes. With a blank Hindsight endpoint, the application works in explicitly labeled local memory mode. Cloud usage may incur credits.

Optional Gemini incident guidance:

```env
INCIDENT_USE_GEMINI=true
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
```

Gemini incident guidance is disabled by default. See [backend/.env.example](backend/.env.example) for the available configuration variables. Never place API keys in the frontend, Git repository, or public submission.

## 8. Demo walkthrough

### Scenario: repeated checkout API failure

1. Open **Incident response**.
2. If no relevant demo history exists, select **New incident → Fill demo example**, create and investigate it, review the synthetic post-mortem example, and confirm it as a simulated workflow. Sync it to Hindsight when Cloud memory is configured.
3. Click **Send demo alert**. The simulated alert is processed, an incident is automatically created, and an investigation is generated with memory.
4. Open **Memory recall**. Review relevant historical post-mortems, Hindsight facts and reflection when available.
5. Compare **Investigate without memory** and **Investigate with memory** on the same incident to demonstrate the value of historical context.
6. Click **Replay last alert**. The existing incident is reused; the duplicate delivery count increases without creating another incident.
7. Review the incident investigation, validate the simulated resolution, and retain an explicitly labeled, verified demo post-mortem.

This demonstrates the memory loop without requiring access to real production systems. Only use real verification statements for outcomes actually checked.

## 9. API overview

The single-server launcher exposes the backend through the `/api` prefix.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | API and database health |
| POST | `/api/auth/login` | Obtain an authenticated session |
| GET | `/api/incidents` | List and inspect incident records |
| POST | `/api/incidents` | Create a manual incident |
| POST | `/api/incidents/{incident_id}/investigate` | Run a with/without-memory investigation |
| POST | `/api/incidents/{incident_id}/postmortem` | Submit a verified post-mortem |
| POST | `/api/incidents/{incident_id}/sync-memory` | Retry verified memory retention |
| POST | `/api/alerts/webhook` | Receive a normalized external alert |
| POST | `/api/alerts/demo` | Generate or replay a synthetic alert |
| GET | `/api/alerts/metrics` | Retrieve alert delivery metrics |

Incident and demo endpoints require an authorized operator or administrator session. The external webhook requires the `X-Alert-Key` header; its secret is generated in `backend/.env` on startup.

Example normalized alert body:

```json
{
  "event_id": "checkout-alert-001",
  "origin": "my-monitor",
  "title": "Checkout service HTTP 500",
  "service": "checkout-api",
  "severity": "high",
  "symptoms": "Database acquisition timeout",
  "evidence": "Sanitized alert summary only"
}
```

The sender must reuse the same event ID for retries and assign a new ID to a genuine new alert. No specific live monitoring adapter is installed. See [START_HERE.md](START_HERE.md) for integration details.

## 10. Project structure

```text
ResolveMind-AI/
├── backend/
│   ├── auth/                 # JWT authentication and roles
│   ├── database/             # SQLAlchemy database configuration
│   ├── knowledge_base/       # Troubleshooting runbooks
│   ├── models/               # Users, tickets, incidents and alerts
│   ├── routes/               # Admin, alert and incident endpoints
│   ├── services/             # Investigation, memory and support logic
│   ├── tests/                # Automated backend tests
│   ├── main.py               # FastAPI application
│   ├── run_local.py          # Local single-server launcher
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/                  # React source code
│   └── dist/                 # Bundled production frontend
├── START.bat                 # Windows entry point
├── start.py                  # Setup, migration and startup
├── RECOVER_PASSWORD.bat
├── START_HERE.md
├── INCIDENT_RESPONSE.md
├── ADMIN_AND_LOGIN.md
├── VALIDATION.md
└── README.md
```

## 11. Validation and test results

The packaged release has been validated in a Python 3.12/Linux build environment:

- **35 backend API tests passed**, including RBAC, verified incident memory, admin access, webhook authentication, alert processing, and duplicate suppression.
- React production build completed successfully.
- Fresh single-server startup and frontend/API serving were smoke-tested.
- Existing credentials and incident history were preserved in an SQLite import smoke test.
- A Windows-specific SQLite backup file-lock bug was corrected by explicitly closing both database connections before renaming the temporary file; the regression check passed.

The Hindsight SDK unit tests use test doubles, not live credentials. The developer reported successful local Windows operation and Hindsight integration during manual testing. See [VALIDATION.md](VALIDATION.md) for the build-environment test details and limitations.

The demo does **not** establish a measured real-world reduction in downtime or mean time to resolution. The dashboard's mean time to closure is calculated from stored incident timestamps and excludes records marked as demo.

## 12. Security and responsible operation

- JWT authentication and role-based access restrict administrative and incident operations.
- External alert delivery is authenticated with a secret header.
- Demo records and operational memory retrieval are separated using memory tags.
- Only human-verified post-mortems are retained as historical outcomes.
- Raw operational logs, customer data, and credentials must not be sent to Cloud memory; enter sanitized evidence and post-mortems.
- No automatic infrastructure repair, rollback, or restarts are executed.
- The application is bound to localhost for the bundled demonstration.

This is not a production security audit, a hardened multi-tenant service, or a substitute for an engineer's judgment.

## 13. Target users and business value

ResolveMind AI is designed for IT operations teams, SRE and DevOps engineers, managed service providers, and technical support teams. Its intended value is less repeated investigation, reusable troubleshooting knowledge, better continuity across on-call shifts, and more structured incident reports.

A potential commercialization path is a team-based SaaS subscription with service integrations, incident analytics, and managed memory. These are business hypotheses rather than demonstrated revenue or savings.

## 14. Future roadmap

- Dedicated live monitoring adapters (Prometheus, Zabbix, and other alerting platforms).
- Slack, Microsoft Teams, and email notifications.
- More advanced incident correlation and runbook management.
- Controlled, approval-based remediation integrations.
- Organization-level data isolation, production deployment, and hardened security.
- Benchmarking memory-assisted investigation against a defined no-memory baseline using independently verified outcomes.

---

**ResolveMind AI** combines automated incident intake, persistent agent memory, and human-verified learning to make previous operational experience accessible during the next incident.

No real incident data, private database, API keys, virtual environment, or generated credentials are included in the distributed source package.
