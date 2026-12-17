from contextlib import contextmanager
from types import SimpleNamespace
from uuid import uuid4
import pytest
from auth.dependencies import get_current_user
from services import incident_memory


@pytest.fixture(autouse=True)
def local_mode(monkeypatch):
    monkeypatch.delenv("HINDSIGHT_API_URL", raising=False)
    monkeypatch.setenv("INCIDENT_USE_GEMINI", "false")


@pytest.fixture
def service():
    return f"checkout-{uuid4().hex[:8]}"


def create(client, service, source="manual"):
    response = client.post("/incidents", json={
        "title": "HTTP 500 checkout", "service": service, "severity": "high",
        "symptoms": "Checkout API database connection pool exhausted HTTP 500",
        "evidence": "Demo logs: database pool exhausted", "source": source,
    })
    assert response.status_code == 201, response.text
    return response.json()


def investigate(client, row, enabled=True):
    response = client.post(f"/incidents/{row['id']}/investigate", json={"use_memory": enabled})
    assert response.status_code == 200, response.text
    return response.json()


def postmortem():
    return {"root_cause": "Database pool configuration exhausted connections",
            "resolution_steps": ["Restored validated pool configuration", "Checked service health"],
            "runbook": "database.txt", "runbook_outcome": "worked",
            "failed_attempts": "Restart alone failed", "verification": "Error rate returned to baseline",
            "lessons": "Validate the configuration before deploy", "verified": True}


def close(client, row):
    result = client.post(f"/incidents/{row['id']}/postmortem", json=postmortem())
    assert result.status_code == 200, result.text
    return result.json()


def test_incident_verified_learning_and_comparison(client, service):
    first = create(client, service)
    assert client.post(f"/incidents/{first['id']}/postmortem", json=postmortem()).status_code == 409
    first = investigate(client, first)
    assert first["investigation"]["memory"]["matches"] == []
    first = close(client, first)
    assert first["memory_status"] == "local_retained"
    assert first["verified_by"] == "test_agent"
    assert client.post(f"/incidents/{first['id']}/postmortem", json=postmortem()).status_code == 409
    assert client.post(f"/incidents/{first['id']}/investigate", json={}).status_code == 409
    next_incident = create(client, service)
    baseline = investigate(client, next_incident, False)
    assert baseline["investigation"]["memory"]["provider"] == "disabled"
    assert baseline["investigation"]["memory"]["matches"] == []
    recalled = investigate(client, next_incident, True)
    match = recalled["investigation"]["memory"]["matches"][0]
    assert match["id"] == first["id"]
    assert match["postmortem"]["failed_attempts"] == "Restart alone failed"
    assert match["postmortem"]["runbook_outcome"] == "worked"
    assert "Restored validated pool configuration" in recalled["investigation"]["steps"]
    # Persisted across an independent HTTP request.
    loaded = client.get(f"/incidents/{next_incident['id']}").json()
    assert loaded["investigation"]["memory"]["matches"][0]["id"] == first["id"]


def test_open_and_other_service_not_recalled(client, service):
    create(client, service)  # unresolved
    close(client, investigate(client, create(client, service+"-other")))
    current = investigate(client, create(client, service))
    assert current["investigation"]["memory"]["matches"] == []


def test_demo_data_isolated(client, service):
    close(client, investigate(client, create(client, service, "demo")))
    current = investigate(client, create(client, service))
    assert current["investigation"]["memory"]["matches"] == []
    demo = investigate(client, create(client, service, "demo"))
    assert len(demo["investigation"]["memory"]["matches"]) == 1


def test_postmortem_requires_verification(client, service):
    row = investigate(client, create(client, service))
    payload = postmortem()
    payload["verified"] = False
    assert client.post(f"/incidents/{row['id']}/postmortem", json=payload).status_code == 422
    assert client.get(f"/incidents/{row['id']}").json()["status"] == "investigating"


def test_viewer_and_unauthenticated_cannot_access(client):
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="viewer", username="viewer")
    assert client.get("/incidents").status_code == 403
    assert client.post("/incidents", json={}).status_code == 403
    client.app.dependency_overrides.clear()
    assert client.get("/incidents").status_code == 401


def test_hindsight_retain_recall_reflect_and_safe_retry(client, service, monkeypatch):
    monkeypatch.setenv("HINDSIGHT_API_URL", "https://example.invalid")
    calls = {}
    class Fake:
        def retain(self, **kwargs):
            calls["retain"] = kwargs
            return SimpleNamespace(success=True, var_async=False)
        def recall(self, **kwargs):
            calls["recall"] = kwargs
            return SimpleNamespace(results=[SimpleNamespace(text="Prior verified pool configuration fix")])
        def reflect(self, **kwargs):
            calls["reflect"] = kwargs
            return SimpleNamespace(text="Check pool metrics first.")
    @contextmanager
    def fake_context():
        yield Fake()
    @contextmanager
    def unavailable():
        raise TimeoutError("simulated outage")
        yield
    monkeypatch.setattr(incident_memory, "hindsight_client", unavailable)
    row = investigate(client, create(client, service))
    assert row["investigation"]["memory"]["provider"] == "local"
    row = close(client, row)
    assert row["status"] == "resolved" and row["memory_status"] == "sync_failed"
    monkeypatch.setattr(incident_memory, "hindsight_client", fake_context)
    retry = client.post(f"/incidents/{row['id']}/sync-memory")
    assert retry.json()["memory_status"] == "hindsight_retained"
    assert calls["retain"]["document_id"] == f"incident-{row['id']}"
    assert "Demo logs" not in calls["retain"]["content"]
    assert calls["retain"]["update_mode"] == "replace"
    next_row = investigate(client, create(client, service))
    memory = next_row["investigation"]["memory"]
    assert memory["provider"] == "hindsight"
    assert memory["reflection"] == "Check pool metrics first."
    assert calls["recall"]["tags"] == calls["retain"]["tags"] == calls["reflect"]["tags"]
    assert calls["recall"]["tags_match"] == "all_strict"


def test_no_false_hindsight_sync_success(client, service, monkeypatch):
    monkeypatch.setenv("HINDSIGHT_API_URL", "https://example.invalid")
    class Fake:
        def retain(self, **_):
            return SimpleNamespace(success=False, var_async=False)
        def recall(self, **_):
            return SimpleNamespace(results=[])
    @contextmanager
    def fake_context():
        yield Fake()
    monkeypatch.setattr(incident_memory, "hindsight_client", fake_context)
    row = close(client, investigate(client, create(client, service)))
    assert row["memory_status"] == "sync_failed"
