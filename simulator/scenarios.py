"""Labeled synthetic mission scenarios for the AEGIS demo reserve."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from simulator.sensors import Hotspot

# Fictional coordinates used only for simulation. Not a real protected area.
SYNTHETIC_SITE = {
    "site_id": "aegis-synthetic-reserve",
    "name": "AEGIS Synthetic Reserve",
    "notice": "SYNTHETIC SITE — coordinates are fictional demo data",
    "home": {"lat": 12.0000, "lon": 122.0000, "alt_m": 42.0},
}

DEFAULT_HOTSPOTS = [
    Hotspot(
        hotspot_id="hs-thermal-ridge",
        kind="thermal",
        lat=12.00135,
        lon=122.00155,
        radius_m=90.0,
        intensity=1.0,
        label="Synthetic canopy thermal ridge",
    ),
    Hotspot(
        hotspot_id="hs-air-creek",
        kind="air",
        lat=12.00085,
        lon=121.99885,
        radius_m=80.0,
        intensity=1.0,
        label="Synthetic creek-side air plume",
    ),
    Hotspot(
        hotspot_id="hs-canopy-gap",
        kind="canopy",
        lat=11.99915,
        lon=122.00110,
        radius_m=85.0,
        intensity=1.0,
        label="Synthetic canopy gap / NDVI drop",
    ),
]


def _wp(lat: float, lon: float, alt_m: float, name: str) -> dict[str, Any]:
    return {"lat": lat, "lon": lon, "alt_m": alt_m, "name": name}


SCENARIOS: dict[str, dict[str, Any]] = {
    "canopy-patrol": {
        "scenario_id": "canopy-patrol",
        "name": "Canopy patrol",
        "summary": "Nominal drone loop over the synthetic reserve with light sensor noise.",
        "vehicle_kind": "drone",
        "start_battery_pct": 96.0,
        "cruise_speed_mps": 8.0,
        "rth_battery_pct": 25.0,
        "inject_link_loss_tick": None,
        "hotspots": [],
        "waypoints": [
            _wp(12.00000, 122.00000, 55.0, "Home pad"),
            _wp(12.00120, 122.00040, 62.0, "North canopy"),
            _wp(12.00110, 122.00140, 64.0, "East ridge"),
            _wp(12.00010, 122.00160, 60.0, "South overlook"),
            _wp(11.99920, 122.00050, 58.0, "West creek"),
            _wp(12.00000, 122.00000, 50.0, "Return home"),
        ],
        "synthetic": True,
    },
    "thermal-hotspot": {
        "scenario_id": "thermal-hotspot",
        "name": "Thermal hotspot survey",
        "summary": "Patrol crosses a synthetic thermal ridge and raises canopy heat alerts.",
        "vehicle_kind": "drone",
        "start_battery_pct": 92.0,
        "cruise_speed_mps": 7.5,
        "rth_battery_pct": 25.0,
        "inject_link_loss_tick": None,
        "hotspots": [DEFAULT_HOTSPOTS[0]],
        "waypoints": [
            _wp(12.00000, 122.00000, 55.0, "Home pad"),
            _wp(12.00070, 122.00080, 60.0, "Approach ridge"),
            _wp(12.00135, 122.00155, 58.0, "Thermal ridge"),
            _wp(12.00160, 122.00090, 62.0, "North hold"),
            _wp(12.00000, 122.00000, 50.0, "Return home"),
        ],
        "synthetic": True,
    },
    "air-quality-plume": {
        "scenario_id": "air-quality-plume",
        "name": "Air quality plume",
        "summary": "Rover track through a synthetic PM2.5 plume along the west creek.",
        "vehicle_kind": "rover",
        "start_battery_pct": 88.0,
        "cruise_speed_mps": 2.2,
        "rth_battery_pct": 22.0,
        "inject_link_loss_tick": None,
        "hotspots": [DEFAULT_HOTSPOTS[1]],
        "waypoints": [
            _wp(12.00000, 122.00000, 42.0, "Home pad"),
            _wp(12.00040, 121.99940, 42.0, "Creek trail"),
            _wp(12.00085, 121.99885, 42.0, "Plume core"),
            _wp(12.00020, 121.99860, 42.0, "Downstream"),
            _wp(12.00000, 122.00000, 42.0, "Return home"),
        ],
        "synthetic": True,
    },
    "canopy-stress": {
        "scenario_id": "canopy-stress",
        "name": "Canopy stress pass",
        "summary": "Drone survey over a synthetic NDVI drop on the south slope.",
        "vehicle_kind": "drone",
        "start_battery_pct": 90.0,
        "cruise_speed_mps": 7.0,
        "rth_battery_pct": 25.0,
        "inject_link_loss_tick": None,
        "hotspots": [DEFAULT_HOTSPOTS[2]],
        "waypoints": [
            _wp(12.00000, 122.00000, 55.0, "Home pad"),
            _wp(11.99960, 122.00070, 57.0, "South slope"),
            _wp(11.99915, 122.00110, 54.0, "Canopy gap"),
            _wp(11.99940, 122.00170, 56.0, "East recover"),
            _wp(12.00000, 122.00000, 50.0, "Return home"),
        ],
        "synthetic": True,
    },
    "low-battery-rth": {
        "scenario_id": "low-battery-rth",
        "name": "Low battery return-to-home",
        "summary": "Starts near the failsafe threshold so return-to-home engages mid-patrol.",
        "vehicle_kind": "drone",
        "start_battery_pct": 27.5,
        "cruise_speed_mps": 8.0,
        "rth_battery_pct": 25.0,
        "inject_link_loss_tick": None,
        "hotspots": [DEFAULT_HOTSPOTS[0]],
        "waypoints": [
            _wp(12.00000, 122.00000, 55.0, "Home pad"),
            _wp(12.00140, 122.00020, 62.0, "Far north"),
            _wp(12.00180, 122.00120, 64.0, "Far northeast"),
            _wp(12.00000, 122.00000, 50.0, "Return home"),
        ],
        "synthetic": True,
    },
    "link-loss-rth": {
        "scenario_id": "link-loss-rth",
        "name": "Link-loss return-to-home",
        "summary": "Simulated command-link loss triggers the return-to-home failsafe.",
        "vehicle_kind": "drone",
        "start_battery_pct": 84.0,
        "cruise_speed_mps": 8.0,
        "rth_battery_pct": 25.0,
        "inject_link_loss_tick": 8,
        "hotspots": [],
        "waypoints": [
            _wp(12.00000, 122.00000, 55.0, "Home pad"),
            _wp(12.00110, 122.00090, 60.0, "Mid loop"),
            _wp(12.00040, 122.00150, 58.0, "East loop"),
            _wp(12.00000, 122.00000, 50.0, "Return home"),
        ],
        "synthetic": True,
    },
}


def get_scenario(scenario_id: str) -> dict[str, Any]:
    if scenario_id not in SCENARIOS:
        known = ", ".join(sorted(SCENARIOS))
        raise KeyError(f"Unknown scenario '{scenario_id}'. Known: {known}")
    payload = deepcopy(SCENARIOS[scenario_id])
    payload["site"] = deepcopy(SYNTHETIC_SITE)
    payload["notice"] = "SYNTHETIC SAMPLE SCENARIO — no hardware attached"
    return payload


def list_scenarios() -> list[dict[str, Any]]:
    items = []
    for scenario_id in SCENARIOS:
        scenario = get_scenario(scenario_id)
        items.append(
            {
                "scenario_id": scenario["scenario_id"],
                "name": scenario["name"],
                "summary": scenario["summary"],
                "vehicle_kind": scenario["vehicle_kind"],
                "waypoint_count": len(scenario["waypoints"]),
                "synthetic": True,
                "notice": scenario["notice"],
            }
        )
    return items
