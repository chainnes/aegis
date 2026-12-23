from backend.triage import offline_triage, triage_mission


def test_offline_triage_continue_when_nominal():
    report = offline_triage(
        mission={"mission_id": "m1", "name": "Patrol", "status": "running", "vehicle_kind": "drone"},
        alerts=[],
        latest_frame={"vehicle": {"battery_pct": 80, "mode": "patrol"}, "failsafe": {"active": False}},
    )
    assert report["source"] == "offline-fallback"
    assert report["recommendation"] == "continue_patrol"
    assert report["synthetic"] is True


def test_offline_triage_rth_on_low_battery():
    report = offline_triage(
        mission={"mission_id": "m1", "name": "Patrol", "status": "running", "vehicle_kind": "drone"},
        alerts=[],
        latest_frame={"vehicle": {"battery_pct": 20, "mode": "patrol"}, "failsafe": {"active": False}},
    )
    assert report["recommendation"] == "return_to_home"


def test_offline_triage_dispatch_on_critical_thermal():
    report = offline_triage(
        mission={"mission_id": "m1", "name": "Survey", "status": "running", "vehicle_kind": "drone"},
        alerts=[
            {
                "kind": "thermal",
                "severity": "critical",
                "label": "Synthetic canopy thermal ridge",
                "acknowledged": False,
            }
        ],
        latest_frame={"vehicle": {"battery_pct": 70, "mode": "patrol"}, "failsafe": {"active": False}},
    )
    assert report["recommendation"] == "dispatch_ground_team"


def test_triage_uses_offline_fallback_without_api_key(monkeypatch):
    monkeypatch.delenv("AEGIS_LLM_API_KEY", raising=False)
    report = triage_mission(
        mission={"mission_id": "m2", "name": "Patrol", "status": "running", "vehicle_kind": "drone"},
        alerts=[],
        latest_frame={"vehicle": {"battery_pct": 88, "mode": "patrol"}, "failsafe": {"active": False}},
        prompt="Any thermal concern?",
    )
    assert report["source"] == "offline-fallback"
    assert "Operator note" in report["summary"]


def test_triage_endpoint_persists_report(client):
    created = client.post(
        "/api/missions",
        json={"name": "Triage demo", "scenario_id": "canopy-patrol", "vehicle_kind": "drone"},
    ).json()
    response = client.post(
        "/api/triage",
        json={"mission_id": created["mission_id"], "prompt": "Hold or continue?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "offline-fallback"
    assert body["recommendation"]
    assert body["report_id"]
