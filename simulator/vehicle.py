"""Simulated patrol drone or rover with battery and return-to-home failsafe."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from simulator.geo import haversine_m, step_toward

VehicleKind = Literal["drone", "rover"]
VehicleMode = Literal[
    "idle",
    "takeoff",
    "patrol",
    "rth",
    "landing",
    "landed",
    "failsafe",
]


@dataclass
class Waypoint:
    lat: float
    lon: float
    alt_m: float
    name: str = "Waypoint"


@dataclass
class VehicleState:
    vehicle_id: str
    kind: VehicleKind
    lat: float
    lon: float
    alt_m: float
    heading_deg: float
    speed_mps: float
    battery_pct: float
    mode: VehicleMode
    waypoint_index: int
    home_lat: float
    home_lon: float
    home_alt_m: float
    link_ok: bool = True
    failsafe_active: bool = False
    failsafe_reason: str | None = None
    distance_to_home_m: float = 0.0
    synthetic: bool = True

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["notice"] = "SYNTHETIC VEHICLE STATE — simulated craft"
        return payload


@dataclass
class PatrolVehicle:
    vehicle_id: str
    kind: VehicleKind
    home_lat: float
    home_lon: float
    home_alt_m: float
    cruise_speed_mps: float
    rth_battery_pct: float
    critical_battery_pct: float = 8.0
    arrival_radius_m: float = 8.0
    waypoints: list[Waypoint] = field(default_factory=list)
    state: VehicleState | None = None

    def arm(self, start_battery_pct: float) -> VehicleState:
        first = self.waypoints[0] if self.waypoints else Waypoint(
            self.home_lat, self.home_lon, self.home_alt_m, "Home pad"
        )
        start_alt = self.home_alt_m if self.kind == "rover" else self.home_alt_m
        self.state = VehicleState(
            vehicle_id=self.vehicle_id,
            kind=self.kind,
            lat=first.lat,
            lon=first.lon,
            alt_m=start_alt,
            heading_deg=0.0,
            speed_mps=0.0,
            battery_pct=start_battery_pct,
            mode="takeoff" if self.kind == "drone" else "patrol",
            waypoint_index=1 if len(self.waypoints) > 1 else 0,
            home_lat=self.home_lat,
            home_lon=self.home_lon,
            home_alt_m=self.home_alt_m,
        )
        return self.state

    def request_rth(self, reason: str) -> None:
        if self.state is None:
            return
        if self.state.mode in {"landed"}:
            return
        self.state.mode = "rth"
        self.state.failsafe_active = True
        self.state.failsafe_reason = reason

    def set_link(self, link_ok: bool) -> None:
        if self.state is None:
            return
        self.state.link_ok = link_ok
        if not link_ok:
            self.request_rth("link_loss")

    def step(self, dt_s: float) -> VehicleState:
        if self.state is None:
            raise RuntimeError("Vehicle is not armed")
        state = self.state
        if state.mode == "landed":
            state.speed_mps = 0.0
            state.distance_to_home_m = haversine_m(
                state.lat, state.lon, state.home_lat, state.home_lon
            )
            return state

        self._drain_battery(dt_s)
        self._evaluate_failsafes()

        if state.mode == "takeoff":
            self._step_takeoff(dt_s)
        elif state.mode in {"patrol", "rth", "failsafe"}:
            self._step_horizontal(dt_s)
        elif state.mode == "landing":
            self._step_landing(dt_s)

        state.distance_to_home_m = round(
            haversine_m(state.lat, state.lon, state.home_lat, state.home_lon), 2
        )
        state.battery_pct = round(max(0.0, state.battery_pct), 2)
        state.lat = round(state.lat, 7)
        state.lon = round(state.lon, 7)
        state.alt_m = round(state.alt_m, 2)
        state.heading_deg = round(state.heading_deg, 1)
        state.speed_mps = round(state.speed_mps, 2)
        return state

    def _drain_battery(self, dt_s: float) -> None:
        state = self.state
        assert state is not None
        if self.kind == "drone":
            rates = {
                "takeoff": 0.12,
                "patrol": 0.07,
                "rth": 0.08,
                "failsafe": 0.08,
                "landing": 0.05,
                "idle": 0.02,
                "landed": 0.0,
            }
        else:
            rates = {
                "takeoff": 0.08,
                "patrol": 0.07,
                "rth": 0.08,
                "failsafe": 0.08,
                "landing": 0.04,
                "idle": 0.02,
                "landed": 0.0,
            }
        state.battery_pct -= rates.get(state.mode, 0.1) * dt_s

    def _evaluate_failsafes(self) -> None:
        state = self.state
        assert state is not None
        if state.mode in {"rth", "landing", "landed"}:
            if state.battery_pct <= self.critical_battery_pct and state.mode == "rth":
                # Continue home; landing happens on arrival. Critical battery is logged.
                state.failsafe_active = True
                state.failsafe_reason = state.failsafe_reason or "critical_battery"
            return
        if state.battery_pct <= self.rth_battery_pct:
            self.request_rth("low_battery")
        elif not state.link_ok:
            self.request_rth("link_loss")

    def _step_takeoff(self, dt_s: float) -> None:
        state = self.state
        assert state is not None
        target_alt = self.waypoints[0].alt_m if self.waypoints else self.home_alt_m + 12.0
        climb_mps = 3.0
        state.alt_m = min(target_alt, state.alt_m + climb_mps * dt_s)
        state.speed_mps = 0.4
        if state.alt_m >= target_alt - 0.05:
            state.mode = "patrol"
            state.speed_mps = self.cruise_speed_mps

    def _current_target(self) -> Waypoint:
        state = self.state
        assert state is not None
        if state.mode in {"rth", "failsafe"}:
            # Hold cruise altitude on the way home; landing starts after arrival.
            hold_alt = state.alt_m if self.kind == "drone" else state.home_alt_m
            return Waypoint(state.home_lat, state.home_lon, hold_alt, "Home pad")
        index = min(state.waypoint_index, max(0, len(self.waypoints) - 1))
        return self.waypoints[index]

    def _step_horizontal(self, dt_s: float) -> None:
        state = self.state
        assert state is not None
        target = self._current_target()
        speed = self.cruise_speed_mps * (0.85 if state.mode == "rth" else 1.0)
        new_lat, new_lon, remaining, heading = step_toward(
            state.lat, state.lon, target.lat, target.lon, speed * dt_s
        )
        state.lat = new_lat
        state.lon = new_lon
        state.heading_deg = heading
        state.speed_mps = speed if remaining > 0 else 0.0

        if self.kind == "drone":
            # Ease altitude toward the active waypoint or home.
            delta = target.alt_m - state.alt_m
            state.alt_m += max(-2.0 * dt_s, min(2.0 * dt_s, delta))
        else:
            state.alt_m = self.home_alt_m

        arrived = remaining <= self.arrival_radius_m
        if not arrived:
            return

        if state.mode in {"rth", "failsafe"}:
            state.lat = state.home_lat
            state.lon = state.home_lon
            state.mode = "landing" if self.kind == "drone" else "landed"
            state.speed_mps = 0.0
            if state.mode == "landed":
                state.alt_m = state.home_alt_m
            return

        # Advance patrol waypoint.
        if state.waypoint_index < len(self.waypoints) - 1:
            state.waypoint_index += 1
        else:
            # Final waypoint reached: land or complete at home.
            home_distance = haversine_m(
                state.lat, state.lon, state.home_lat, state.home_lon
            )
            if home_distance <= self.arrival_radius_m + 2:
                state.mode = "landing" if self.kind == "drone" else "landed"
            else:
                self.request_rth("mission_complete")
                state.failsafe_active = False
                state.failsafe_reason = None
                state.mode = "rth"

    def _step_landing(self, dt_s: float) -> None:
        state = self.state
        assert state is not None
        state.speed_mps = 0.3
        state.alt_m = max(state.home_alt_m, state.alt_m - 2.5 * dt_s)
        if state.alt_m <= state.home_alt_m + 0.05:
            state.alt_m = state.home_alt_m
            state.mode = "landed"
            state.speed_mps = 0.0
