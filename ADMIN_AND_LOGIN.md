# ResolveMind AI — login repair & administration (Phase 2)

## Upgrade an existing local installation

Stop the frontend and backend (Ctrl+C). Before copying changes, make a backup of the existing backend/.env, backend/tickets.db (or the database file specified by DATABASE_URL), any custom runbooks/operational data, and frontend/.env. Do not replace the database with a blank one.

Extract this version to a new folder. Copy your existing backend/.env and database into the new backend directory, keeping the same DATABASE_URL and JWT secret. Copy the frontend/.env if you have custom settings; check the port as described below. Alternatively merge the updated source into your old project, preserving local environment files, DB and any other custom changes.

## Run Windows PowerShell backend on port 8001

From the new project root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If the environment file is missing, make it using Copy-Item .env.example .env, then replace JWT_SECRET_KEY with a newly generated secret. Do not overwrite an existing .env. Use the same DB for all commands.

### Verify existing accounts and safely recover a password

```powershell
python recover_account.py --list
python recover_account.py --reset YOUR_USERNAME
```

The list shows the SQLite file and account names/roles/status. The second command prompts for a new password twice; password input is not displayed. Use the actual username or email. Password reset invalidates the user's previous JWT sessions. It does not automatically activate an inactive account or grant a role.

If the list is empty, the database might not have been copied or the app might have used another DATABASE_URL. Check the original database backup before creating a replacement account.

### First administrator

An existing public registration is a viewer. To promote the first admin, use the local command from backend with the account's exact username and registered email:

```powershell
python provision_operator.py YOUR_USERNAME --email YOUR_REGISTERED_EMAIL --role admin
```

For a new account the script prompts you for a password. The script is intended for the administrator of the local installation. No default administrator or password is shipped.

Start the API:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8001
```

Check http://127.0.0.1:8001/health and http://127.0.0.1:8001/docs.

## Frontend

In another terminal, from the root:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

The default Vite proxy forwards /api to http://127.0.0.1:8001, so no frontend configuration is required for this port. If frontend/.env already sets VITE_API_URL to a direct URL, ensure it actually points to your backend, or set VITE_API_URL= and BACKEND_URL=http://127.0.0.1:8001. If backend runs on port 8000, set BACKEND_URL=http://127.0.0.1:8000 or VITE_API_URL=http://127.0.0.1:8000. Restart Vite after editing configuration. For a separate production host use a reverse proxy for /api or a properly configured absolute VITE_API_URL.

Open http://localhost:5173/login. Enter username **or registered email** and password. Administrators are redirected to /admin; other accounts go to the support dashboard. Registration remains viewer-only. Old Phase 1 tokens are rejected after the auth upgrade, so log in again. Password change also invalidates previous tokens.

## Admin dashboard

- Overview: users, tickets, unresolved incidents, Hindsight sync count.
- Users: create accounts, search/paginate, change role, activate/deactivate accounts.
- Tickets: open recent tickets or the full support dashboard.
- Incidents: open incidents, investigate, verify closure and manage sync using the existing incident workspace.
- Memory: provider configuration and retention/sync counts (no credentials are exposed).
- Audit log: recent account creations and role/status updates made through admin endpoints.

Backend role checks enforce access regardless of frontend storage. Administrator cannot modify their own status or role through the dashboard. Active account status and current role are checked on every authenticated API call. Verified incident history is not editable through the admin dashboard; closure remains human verified.

## API

GET /admin/overview
GET /admin/users?q=&offset=0&limit=25
POST /admin/users
PATCH /admin/users/{id}
GET /admin/audit

All require an active administrator JWT. The audit log records admin account management actions, not every action in the system or local CLI changes. No ticket/incident data is erased by account changes.

## Verification and limitations

Run tests against a disposable database:

```powershell
$env:JWT_SECRET_KEY="test-only-secret"
$env:DATABASE_URL="sqlite:///./test_phase2.db"
python -m pytest tests test_approval.py test_resolution.py -q
Remove-Item Env:DATABASE_URL
Remove-Item Env:JWT_SECRET_KEY
```

Live Hindsight/Gemini credentials and the legacy RAG integration require separate testing. This remains a local single-workspace MVP, not a production security audit. Do not deploy on the public internet without additional protections, including HTTPS, rate limiting, session lifecycle controls, stronger transaction/concurrency handling and tenant isolation.
