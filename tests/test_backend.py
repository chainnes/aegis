import time
from pathlib import Path


def test_health_and_scenarios(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["synthetic"] is True

    scenarios = client.get("/api/scenarios")
    assert scenarios.status_code == 200
    ids = {item["scenario_id"] for item in scenarios.json()["scenarios"]}
    assert "canopy-patrol" in ids
    assert "low-battery-rth" in ids


def test_dashboard_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "AEGIS Mission Control" in response.text
    css = client.get("/css/styles.css")
    js = client.get("/js/app.js")
    icon = client.get("/favicon.ico")
    assert css.status_code == 200
    assert js.status_code == 200
    assert icon.status_code == 200


def test_mission_lifecycle_stores_telemetry_and_alerts(client):
    created = client.post(
        "/api/missions",
        json={
            "name": "Thermal survey",
            "scenario_id": "thermal-hotspot",
            "vehicle_kind": "drone",
        },
    )
    assert created.status_code == 200
    mission_id = created.json()["mission_id"]
    assert created.json()["synthetic"] is True

    started = client.post(f"/api/missions/{mission_id}/start")
    assert started.status_code == 200

    frames = []
    for _ in range(80):
        payload = client.get(f"/api/telemetry?mission_id={mission_id}&limit=500").json()
        frames = payload["frames"]
        if frames and frames[-1]["vehicle"]["mode"] == "landed":
            break
        time.sleep(0.03)

    assert frames, "expected synthetic telemetry frames"
    assert frames[0]["synthetic"] is True
    latest = client.get(f"/api/telemetry/latest?mission_id={mission_id}").json()
    assert latest["frame"]["mission_id"] == mission_id

    alerts = client.get(f"/api/alerts?mission_id={mission_id}").json()["alerts"]
    assert alerts
    assert any(alert["kind"] in {"thermal", "failsafe"} for alert in alerts)

    alert_id = alerts[0]["alert_id"]
    acked = client.post(f"/api/alerts/{alert_id}/ack", json={"acknowledged": True})
    assert acked.status_code == 200
    assert acked.json()["acknowledged"] is True

    detail = client.get(f"/api/missions/{mission_id}")
    assert detail.status_code == 200
    listed = client.get("/api/missions").json()["missions"]
    assert any(item["mission_id"] == mission_id for item in listed)


def test_operator_rth_command(client):
    created = client.post(
        "/api/missions",
        json={"name": "RTH drill", "scenario_id": "canopy-patrol", "vehicle_kind": "drone"},
    ).json()
    mission_id = created["mission_id"]
    client.post(f"/api/missions/{mission_id}/start")
    time.sleep(0.08)
    rth = client.post(f"/api/missions/{mission_id}/rth")
    assert rth.status_code == 200
    assert rth.json()["command"] == "rth"

    saw_rth = False
    for _ in range(80):
        latest = client.get(f"/api/telemetry/latest?mission_id={mission_id}").json()["frame"]
        if latest and latest["vehicle"]["mode"] in {"rth", "landing", "landed"}:
            saw_rth = True
            break
        time.sleep(0.03)
    assert saw_rth


def test_ingest_external_simulator_frame(client):
    frame = {
        "mission_id": "external-sim-1",
        "tick": 1,
        "vehicle": {"lat": 12.0, "lon": 122.0, "battery_pct": 90, "mode": "patrol", "kind": "drone"},
        "sensors": {"air_pm25_ugm3": 12.2},
        "failsafe": {"active": False},
        "synthetic": True,
    }
    stored = client.post("/api/telemetry", json=frame)
    assert stored.status_code == 200
    latest = client.get("/api/telemetry/latest?mission_id=external-sim-1").json()
    assert latest["frame"]["mission_id"] == "external-sim-1"


def test_supabase_schema_is_ready():
    schema = Path("backend/supabase_schema.sql").read_text(encoding="utf-8")
    assert "create table if not exists public.missions" in schema
    assert "telemetry_frames" in schema
    assert "alerts" in schema
    assert "triage_reports" in schema
    sqlite = Path("backend/schema.sql").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS missions" in sqlite
