from simulator.engine import MissionEngine, run_scenario
from simulator.geo import haversine_m, step_toward
from simulator.scenarios import get_scenario, list_scenarios
from simulator.sensors import sample_sensors
from simulator.vehicle import PatrolVehicle, Waypoint
import random


def test_haversine_zero_and_known_scale():
    assert haversine_m(12.0, 122.0, 12.0, 122.0) == 0
    # One degree of latitude is about 111 km.
    distance = haversine_m(12.0, 122.0, 13.0, 122.0)
    assert 110_000 < distance < 112_500


def test_step_toward_reaches_nearby_target():
    lat, lon, remaining, heading = step_toward(12.0, 122.0, 12.00001, 122.0, 50)
    assert remaining == 0
    assert lat == 12.00001
    assert 0 <= heading <= 360


def test_scenarios_are_labeled_synthetic():
    scenarios = list_scenarios()
    assert len(scenarios) >= 5
    for item in scenarios:
        assert item["synthetic"] is True
        detail = get_scenario(item["scenario_id"])
        assert "SYNTHETIC" in detail["notice"]
        assert detail["site"]["site_id"] == "aegis-synthetic-reserve"


def test_canopy_patrol_emits_labeled_frames_and_lands():
    frames = run_scenario("canopy-patrol", max_ticks=400, seed=7)
    assert frames
    assert frames[0]["synthetic"] is True
    assert "SYNTHETIC" in frames[0]["notice"]
    assert frames[-1]["vehicle"]["mode"] == "landed"
    modes = {frame["vehicle"]["mode"] for frame in frames}
    assert "patrol" in modes or "takeoff" in modes


def test_low_battery_triggers_return_to_home():
    frames = run_scenario("low-battery-rth", max_ticks=400, seed=3)
    reasons = {frame["failsafe"]["reason"] for frame in frames if frame["failsafe"]["active"]}
    modes = [frame["vehicle"]["mode"] for frame in frames]
    assert "low_battery" in reasons
    assert "rth" in modes
    assert frames[-1]["vehicle"]["mode"] == "landed"


def test_link_loss_triggers_return_to_home():
    frames = run_scenario("link-loss-rth", max_ticks=400, seed=4)
    assert any(frame["failsafe"]["reason"] == "link_loss" for frame in frames)
    assert any(frame["vehicle"]["link_ok"] is False for frame in frames)
    assert frames[-1]["vehicle"]["mode"] == "landed"


def test_thermal_scenario_raises_anomaly():
    frames = run_scenario("thermal-hotspot", max_ticks=400, seed=7)
    anomalies = [
        anomaly
        for frame in frames
        for anomaly in frame["sensors"]["anomalies"]
        if anomaly["kind"] == "thermal"
    ]
    assert anomalies
    assert max(frame["sensors"]["thermal_hotspot_c"] for frame in frames) >= 38.0


def test_air_and_canopy_thresholds():
    frames = run_scenario("air-quality-plume", max_ticks=500, seed=7)
    assert max(frame["sensors"]["air_pm25_ugm3"] for frame in frames) >= 35.0
    canopy = run_scenario("canopy-stress", max_ticks=400, seed=7)
    assert min(frame["sensors"]["canopy_ndvi"] for frame in canopy) <= 0.45


def test_rth_holds_cruise_altitude_until_home():
    engine = MissionEngine(scenario=get_scenario("canopy-patrol"), seed=1)
    for _ in range(10):
        engine.step()
    assert engine.vehicle.state.mode == "patrol"
    cruise_alt = engine.vehicle.state.alt_m
    engine.request_rth("operator_rth")
    frame = engine.step()
    assert frame["vehicle"]["mode"] == "rth"
    assert frame["vehicle"]["alt_m"] >= cruise_alt - 2.5
    assert frame["vehicle"]["alt_m"] > engine.vehicle.home_alt_m + 5


def test_operator_rth_from_engine():
    engine = MissionEngine(scenario=get_scenario("canopy-patrol"), seed=1)
    for _ in range(6):
        engine.step()
    engine.request_rth("operator_rth")
    frame = engine.step()
    assert frame["vehicle"]["mode"] in {"rth", "landing", "landed"}
    assert frame["failsafe"]["reason"] == "operator_rth"


def test_rover_stays_at_home_altitude():
    vehicle = PatrolVehicle(
        vehicle_id="rover-1",
        kind="rover",
        home_lat=12.0,
        home_lon=122.0,
        home_alt_m=42.0,
        cruise_speed_mps=2.0,
        rth_battery_pct=20.0,
        waypoints=[
            Waypoint(12.0, 122.0, 42.0, "Home"),
            Waypoint(12.0002, 122.0, 42.0, "North"),
        ],
    )
    vehicle.arm(90.0)
    state = vehicle.step(1.0)
    assert state.kind == "rover"
    assert state.alt_m == 42.0


def test_sensor_reading_is_deterministic_with_seed():
    rng_a = random.Random(11)
    rng_b = random.Random(11)
    a = sample_sensors(12.0, 122.0, [], rng_a, 0)
    b = sample_sensors(12.0, 122.0, [], rng_b, 0)
    assert a.air_pm25_ugm3 == b.air_pm25_ugm3
    assert a.to_dict()["synthetic"] is True
