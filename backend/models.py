"""Pydantic models for the AEGIS API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class WaypointIn(BaseModel):
    lat: float
    lon: float
    alt_m: float = 55.0
    name: str = "Waypoint"


class MissionCreate(BaseModel):
    name: str = "Untitled mission"
    scenario_id: str | None = "canopy-patrol"
    vehicle_kind: Literal["drone", "rover"] = "drone"
    waypoints: list[WaypointIn] = Field(default_factory=list)
    start_battery_pct: float = 95.0
    notes: str | None = None


class TelemetryIn(BaseModel):
    frame_id: str | None = None
    mission_id: str
    tick: int = 0
    timestamp_unix: float | None = None
    vehicle: dict[str, Any] = Field(default_factory=dict)
    sensors: dict[str, Any] = Field(default_factory=dict)
    failsafe: dict[str, Any] = Field(default_factory=dict)
    synthetic: bool = True
    notice: str = "SYNTHETIC SAMPLE TELEMETRY"


class AlertAck(BaseModel):
    acknowledged: bool = True


class TriageRequest(BaseModel):
    mission_id: str | None = None
    prompt: str | None = None
