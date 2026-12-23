"""In-process mission runner that streams synthetic telemetry into the store."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from backend.store import Store
from simulator.engine import MissionEngine, build_engine_from_mission


AlertSink = Callable[[dict[str, Any]], Any]
FrameSink = Callable[[dict[str, Any]], Any]


class MissionRuntime:
    def __init__(self, store: Store) -> None:
        self.store = store
        self.engines: dict[str, MissionEngine] = {}
        self.tasks: dict[str, asyncio.Task[None]] = {}
        self.tick_interval_s = 1.0
        self._alert_keys: dict[str, set[tuple[str, str]]] = {}

    def is_running(self, mission_id: str) -> bool:
        task = self.tasks.get(mission_id)
        return task is not None and not task.done()

    async def start(
        self,
        mission: dict[str, Any],
        *,
        on_frame: FrameSink | None = None,
        on_alert: AlertSink | None = None,
        start_battery_pct: float = 95.0,
    ) -> None:
        mission_id = mission["mission_id"]
        if self.is_running(mission_id):
            return
        for other_id in list(self.tasks):
            if other_id != mission_id and self.is_running(other_id):
                await self.cancel(other_id)
        engine = build_engine_from_mission(
            mission_id=mission_id,
            scenario_id=mission.get("scenario_id"),
            vehicle_kind=mission.get("vehicle_kind") or "drone",
            waypoints=mission.get("waypoints") or [],
            start_battery_pct=start_battery_pct,
        )
        self.engines[mission_id] = engine
        self._alert_keys[mission_id] = set(self.store.recent_alert_keys(mission_id))
        self.store.set_mission_status(mission_id, "running", started=True)
        self.tasks[mission_id] = asyncio.create_task(
            self._loop(mission_id, on_frame=on_frame, on_alert=on_alert)
        )

    def request_rth(self, mission_id: str) -> bool:
        engine = self.engines.get(mission_id)
        if engine is None:
            return False
        engine.request_rth("operator_rth")
        return True

    async def cancel(self, mission_id: str) -> None:
        task = self.tasks.get(mission_id)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self.store.set_mission_status(mission_id, "aborted", ended=True)

    async def abort(self, mission_id: str) -> None:
        await self.cancel(mission_id)

    async def _loop(
        self,
        mission_id: str,
        *,
        on_frame: FrameSink | None,
        on_alert: AlertSink | None,
    ) -> None:
        engine = self.engines[mission_id]
        try:
            while not engine.complete and engine.tick < 500:
                frame = engine.step()
                self.store.insert_frame(frame)
                if on_frame:
                    result = on_frame(frame)
                    if asyncio.iscoroutine(result):
                        await result
                for alert in self._alerts_from_frame(frame):
                    stored = self.store.insert_alert(alert)
                    if on_alert:
                        result = on_alert(stored)
                        if asyncio.iscoroutine(result):
                            await result
                await asyncio.sleep(self.tick_interval_s)
            status = "completed" if engine.complete else "tick_limit"
            self.store.set_mission_status(mission_id, status, ended=True)
        except asyncio.CancelledError:
            self.store.set_mission_status(mission_id, "aborted", ended=True)
            raise

    def _alerts_from_frame(self, frame: dict[str, Any]) -> list[dict[str, Any]]:
        mission_id = frame["mission_id"]
        seen = self._alert_keys.setdefault(mission_id, set())
        created: list[dict[str, Any]] = []
        sensors = frame.get("sensors") or {}
        vehicle = frame.get("vehicle") or {}
        failsafe = frame.get("failsafe") or {}

        candidates: list[dict[str, Any]] = []
        for anomaly in sensors.get("anomalies") or []:
            if anomaly.get("severity") not in {"warning", "critical"}:
                continue
            candidates.append(
                {
                    "mission_id": mission_id,
                    "frame_id": frame["frame_id"],
                    "kind": anomaly.get("kind", "environment"),
                    "severity": anomaly.get("severity", "warning"),
                    "label": anomaly.get("label", "Synthetic environmental anomaly"),
                    "lat": anomaly.get("lat", vehicle.get("lat")),
                    "lon": anomaly.get("lon", vehicle.get("lon")),
                    "synthetic": True,
                    "notice": "SYNTHETIC SAMPLE ALERT",
                }
            )
        if failsafe.get("active"):
            candidates.append(
                {
                    "mission_id": mission_id,
                    "frame_id": frame["frame_id"],
                    "kind": "failsafe",
                    "severity": "critical",
                    "label": f"Failsafe active: {failsafe.get('reason') or 'unknown'}",
                    "lat": vehicle.get("lat"),
                    "lon": vehicle.get("lon"),
                    "synthetic": True,
                    "notice": "SYNTHETIC SAMPLE ALERT",
                }
            )

        for item in candidates:
            key = (item["kind"], item["label"])
            if key in seen:
                continue
            seen.add(key)
            created.append(item)
        return created
