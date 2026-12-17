# ResolveMind AI — Final Hackathon Edition

## Windows quick start (single command)

1. Extract the entire ZIP to a **new folder**. Keep the earlier Phase 2 installation unchanged.
2. Open the extracted `ResolveMind-AI` folder and double-click **START.bat**. Alternatively, run `python start.py` from that folder.
3. The launcher usually recognizes the previous installation at `Downloads\ResolveMind-AI-Phase2\ResolveMind-AI\backend`. On first startup it copies its existing .env and consistent SQLite database snapshot into the new folder without editing the old installation. It reuses the old virtual environment if the required dependencies are installed.
4. The browser should open `http://127.0.0.1:8010/incidents`. If port 8010 is unavailable, use the actual URL printed in the terminal. The interface and API run on one port; no Vite, Node.js, or separate frontend terminal is needed.
5. Log in using your **existing administrator credentials** if imported. For a clean install, the launcher prints a newly generated admin password once. Keep it private. Use RECOVER_PASSWORD.bat to reset it later.

If your previous backend lives elsewhere:
```powershell
python start.py --from "C:\Users\sajid\Downloads\ResolveMind-AI-Phase2\ResolveMind-AI\backend"
```
Run that **before** the first launch so the copy is created. The launcher never overwrites an existing local database. If you prefer starting empty use `python start.py --no-import`.

Fresh installations need Python 3.10+ (3.11 or 3.12 recommended) and Internet to install requirements on the first run. The prebuilt frontend is included. Do not share .env, tickets.db, or generated credentials; the ZIP intentionally contains none. The launcher is loopback-only and is a local hackathon MVP, not a hardened multi-tenant production service.

## 3-minute demo

1. Open incident response. If you copied a prior demo resolution, select it and check its Hindsight sync status. If no history exists yet, click New incident → Fill demo example → Create → Investigate → Fill demo post-mortem, review the explicitly synthetic example, and confirm only as a simulated workflow. Sync the demo record to your Cloud memory bank if configured.
2. Click the **Send demo alert** button in Automated incident intake. It sends a synthetic alert through the same processing engine used by external webhooks and automatically creates an incident and investigates with memory. No live infrastructure changes are made.
3. **Replay last alert** demonstrates persistent duplicate suppression. Unique alerts stays constant and Duplicate deliveries increases. The original incident ID is reused.
4. Expand Memory recall. The UI distinguishes prior verified local post-mortems from Hindsight facts; the two investigations can be compared using the existing with/without memory buttons.
5. A human still reviews the resolution and can retain sanitized verified post-mortems. Synthetic demo alerts and operational incidents use different memory tags; a demo alert recalls **demo** history only.
6. The dashboard also displays mean time from creation to closure for records not labeled demo (not measured downtime or proven savings).

## Cloud memory settings

If settings were imported from the working Phase 2 folder, no API key entry is necessary. Otherwise edit `backend/.env` (never frontend):
```env
HINDSIGHT_API_URL=https://api.hindsight.ai
HINDSIGHT_API_KEY=YOUR_OWN_HINDSIGHT_CLOUD_KEY
HINDSIGHT_BANK_ID=resolvemind-incidents-demo
```
A Cloud key is required, not an inference-only key. Restart START.bat after edits. A blank endpoint uses the local persistent verified memory fallback and the UI identifies it. Cloud/API usage may consume credits. Use only sanitized information in cloud requests. The existing optional Gemini integration is disabled by default for incidents; set INCIDENT_USE_GEMINI=true and configure a valid Gemini key only if you want model-generated guidance. Ticket AI features also need their configured model/key as in Phase 2.

## Authenticated external webhook

The launcher creates a random ALERT_WEBHOOK_KEY inside backend/.env. **Do not expose it or use it in browser JavaScript.** From another local process, POST `http://127.0.0.1:8010/api/alerts/webhook` with header `X-Alert-Key`. Replace port with the printed port. Example payload:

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
The API accepts low/medium/high/critical. The sender must use a stable event_id for retries and a new ID for a genuinely new alert. On failure to investigate, the incident is still saved for manual review. Duplicate detection is keyed by origin and event ID, not just by similar symptoms. The built-in demo endpoint instead uses authenticated operator sessions and synthetic records. Actual monitoring adapters, email/Slack notifications, enterprise isolation and deployment are future extensions; they are not required for this local demo. A monitoring server must be configured to send the normalized payload; no live monitoring tool is installed by this bundle.

## Development

Source remains in backend/ and frontend/. The normal two-terminal developer setup also still works (see ADMIN_AND_LOGIN.md and INCIDENT_RESPONSE.md). If editing the frontend run npm ci and npm run build in frontend/ to refresh the bundled dist. To run API tests, configure a temporary SQLite DATABASE_URL, throwaway JWT secret, and blank cloud endpoint (never test against real data).

Troubleshooting: if the old process is still open, you can keep it running; the new one uses another port. For a 403 from Hindsight, verify you have a Cloud key in backend/.env, not an inference-only key. The browser shows local fallback when Cloud recall fails. To stop ResolveMind, Ctrl+C in the launcher window.
