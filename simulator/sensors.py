"""Synthetic air, thermal, and canopy sensors with labeled anomaly fields."""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass
from typing import Any

from simulator.geo import haversine_m


@dataclass(frozen=True)
class Hotspot:
    hotspot_id: str
    kind: str  # air | thermal | canopy
    lat: float
    lon: float
    radius_m: float
    intensity: float
    label: str


@dataclass
class SensorReading:
    air_pm25_ugm3: float
    air_co2_ppm: float
    air_voc_index: float
    thermal_canopy_c: float
    thermal_hotspot_c: float
    canopy_ndvi: float
    canopy_cover_pct: float
    anomalies: list[dict[str, Any]]
    synthetic: bool = True

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["notice"] = "SYNTHETIC SAMPLE TELEMETRY — not a field measurement"
        return payload


def _influence(lat: float, lon: float, spot: Hotspot) -> float:
    distance = haversine_m(lat, lon, spot.lat, spot.lon)
    if distance >= spot.radius_m:
        return 0.0
    # Smooth cosine falloff from the hotspot center.
    return spot.intensity * 0.5 * (1.0 + math.cos(math.pi * distance / spot.radius_m))


def sample_sensors(
    lat: float,
    lon: float,
    hotspots: list[Hotspot],
    rng: random.Random,
    tick: int,
) -> SensorReading:
    """Generate one synthetic sensor frame at the vehicle position."""
    diurnal = math.sin(tick / 18.0)
    air_pm25 = 11.0 + 1.4 * diurnal + rng.uniform(-0.4, 0.4)
    air_co2 = 418.0 + 4.0 * diurnal + rng.uniform(-1.5, 1.5)
    air_voc = 22.0 + rng.uniform(-1.0, 1.0)
    thermal_canopy = 27.4 + 0.8 * diurnal + rng.uniform(-0.15, 0.15)
    thermal_hotspot = thermal_canopy + 0.4
    canopy_ndvi = 0.74 + 0.02 * diurnal + rng.uniform(-0.01, 0.01)
    canopy_cover = 81.0 + rng.uniform(-0.6, 0.6)

    anomalies: list[dict[str, Any]] = []
    for spot in hotspots:
        weight = _influence(lat, lon, spot)
        if weight <= 0.02:
            continue
        if spot.kind == "air":
            air_pm25 += 48.0 * weight
            air_co2 += 90.0 * weight
            air_voc += 40.0 * weight
        elif spot.kind == "thermal":
            thermal_hotspot += 18.0 * weight
            thermal_canopy += 6.0 * weight
        elif spot.kind == "canopy":
            canopy_ndvi -= 0.38 * weight
            canopy_cover -= 28.0 * weight

        severity = "critical" if weight >= 0.65 else "warning" if weight >= 0.28 else "info"
        anomalies.append(
            {
                "hotspot_id": spot.hotspot_id,
                "kind": spot.kind,
                "severity": severity,
                "influence": round(weight, 3),
                "label": spot.label,
                "lat": lat,
                "lon": lon,
                "synthetic": True,
            }
        )

    canopy_ndvi = max(0.05, min(0.92, canopy_ndvi))
    canopy_cover = max(5.0, min(98.0, canopy_cover))

    # Threshold alerts even if a hotspot influence is modest.
    if air_pm25 >= 35.0:
        anomalies.append(
            {
                "hotspot_id": "threshold-air-pm25",
                "kind": "air",
                "severity": "critical" if air_pm25 >= 55.0 else "warning",
                "influence": 1.0,
                "label": "Synthetic PM2.5 threshold exceeded",
                "lat": lat,
                "lon": lon,
                "synthetic": True,
            }
        )
    if thermal_hotspot >= 38.0:
        anomalies.append(
            {
                "hotspot_id": "threshold-thermal",
                "kind": "thermal",
                "severity": "critical" if thermal_hotspot >= 45.0 else "warning",
                "influence": 1.0,
                "label": "Synthetic thermal hotspot threshold exceeded",
                "lat": lat,
                "lon": lon,
                "synthetic": True,
            }
        )
    if canopy_ndvi <= 0.45:
        anomalies.append(
            {
                "hotspot_id": "threshold-canopy",
                "kind": "canopy",
                "severity": "critical" if canopy_ndvi <= 0.32 else "warning",
                "influence": 1.0,
                "label": "Synthetic canopy stress threshold exceeded",
                "lat": lat,
                "lon": lon,
                "synthetic": True,
            }
        )

    # Deduplicate by hotspot_id, keeping the strongest influence.
    unique: dict[str, dict[str, Any]] = {}
    for item in anomalies:
        current = unique.get(item["hotspot_id"])
        if current is None or item["influence"] >= current["influence"]:
            unique[item["hotspot_id"]] = item

    return SensorReading(
        air_pm25_ugm3=round(air_pm25, 2),
        air_co2_ppm=round(air_co2, 1),
        air_voc_index=round(air_voc, 1),
        thermal_canopy_c=round(thermal_canopy, 2),
        thermal_hotspot_c=round(thermal_hotspot, 2),
        canopy_ndvi=round(canopy_ndvi, 3),
        canopy_cover_pct=round(canopy_cover, 1),
        anomalies=list(unique.values()),
    )
