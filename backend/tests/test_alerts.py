from uuid import uuid4
from types import SimpleNamespace
from auth.dependencies import get_current_user


def alert(event_id):
    return dict(event_id=event_id, title="Backend connection timeout", service="test-monitor",
                severity="high", symptoms="Database pool timeout", origin="test")


def test_webhook_auth_dedup_and_investigation(client, monkeypatch):
    monkeypatch.setenv("ALERT_WEBHOOK_KEY", "unit-test-secret")
    monkeypatch.delenv("HINDSIGHT_API_URL", raising=False)
    monkeypatch.setenv("INCIDENT_USE_GEMINI", "false")
    data = alert(uuid4().hex)
    assert client.post("/alerts/webhook", json=data).status_code == 403
    h = {"X-Alert-Key": "unit-test-secret"}
    first = client.post("/alerts/webhook", json=data, headers=h)
    assert first.status_code == 200, first.text
    first = first.json()
    assert not first["duplicate"]
    assert first["incident"]["status"] == "investigating"
    assert first["incident"]["source"] == "monitoring"
    assert first["incident"]["investigation"]["hypothesis"]
    replay = client.post("/alerts/webhook", json=data, headers=h).json()
    assert replay["duplicate"] and replay["deliveries"] == 2
    assert replay["incident"]["id"] == first["incident"]["id"]


def test_demo_isolation_and_replay(client, monkeypatch):
    monkeypatch.delenv("HINDSIGHT_API_URL", raising=False)
    monkeypatch.setenv("INCIDENT_USE_GEMINI", "false")
    data = client.post("/alerts/demo", json={}).json()
    assert data["incident"]["source"] == "demo"
    assert data["incident"]["investigation"]["memory"]["provider"] == "local"
    replay = client.post("/alerts/demo", json={"event_id": data["event_id"]}).json()
    assert replay["duplicate"]
    assert replay["incident"]["id"] == data["incident"]["id"]
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(role="viewer", username="viewer")
    assert client.post("/alerts/demo", json={}).status_code == 403
    assert client.get("/alerts/metrics").status_code == 403


def test_investigation_error_preserves_alert(client, monkeypatch):
    import routes.alerts
    monkeypatch.setenv("ALERT_WEBHOOK_KEY", "test")
    def fail(*args, **kwargs):
        raise RuntimeError("test")
    monkeypatch.setattr(routes.alerts, "investigate", fail)
    r = client.post("/alerts/webhook", json=alert(uuid4().hex), headers={"X-Alert-Key":"test"}).json()
    assert r["incident"]["status"] == "open"
    assert r["warning"]
