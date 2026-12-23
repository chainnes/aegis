"""FastAPI application for AEGIS Mission Control."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.db import connect, init_db
from backend.models import AlertAck, MissionCreate, TelemetryIn, TriageRequest
from backend.runtime import MissionRuntime
from backend.store import Store
from backend.triage import triage_mission
from simulator.scenarios import SYNTHETIC_SITE, get_scenario, list_scenarios

ROOT = Path(__file__).resolve().parent.parent
DASHBOARD_DIR = ROOT / "dashboard"


class LiveHub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.clients.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self.clients.discard(websocket)

    async def broadcast(self, message: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        async with self._lock:
            clients = list(self.clients)
        for client in clients:
            try:
                await client.send_json(message)
            except Exception:
                stale.append(client)
        for client in stale:
            await self.disconnect(client)


def create_app(db_file: str | None = None) -> FastAPI:
    if db_file:
        os.environ["AEGIS_DB_PATH"] = db_file
    conn = connect()
    init_db(conn)
    store = Store(conn)
    runtime = MissionRuntime(store)
    hub = LiveHub()

    app = FastAPI(
        title="AEGIS Mission Control API",
        description=(
            "Angelic Environmental Guardians and Information Service. "
            "Local MVP using synthetic sample telemetry."
        ),
        version="0.1.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.store = store
    app.state.runtime = runtime
    app.state.hub = hub

    async def on_frame(frame: dict[str, Any]) -> None:
        await hub.broadcast({"type": "telemetry", "payload": frame})

    async def on_alert(alert: dict[str, Any]) -> None:
        await hub.broadcast({"type": "alert", "payload": alert})

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "AEGIS",
            "synthetic": True,
            "notice": "Local MVP running on synthetic sample data. No hardware required.",
        }

    @app.get("/api/site")
    def site() -> dict[str, Any]:
        return SYNTHETIC_SITE

    @app.get("/api/scenarios")
    def scenarios() -> dict[str, Any]:
        return {"scenarios": list_scenarios(), "synthetic": True}

    @app.get("/api/scenarios/{scenario_id}")
    def scenario_detail(scenario_id: str) -> dict[str, Any]:
        try:
            return get_scenario(scenario_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/missions")
    def create_mission(body: MissionCreate) -> dict[str, Any]:
        waypoints = [wp.model_dump() for wp in body.waypoints]
        scenario_id = body.scenario_id
        vehicle_kind = body.vehicle_kind
        if scenario_id:
            try:
                scenario = get_scenario(scenario_id)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            if not waypoints:
                waypoints = scenario["waypoints"]
            vehicle_kind = body.vehicle_kind or scenario["vehicle_kind"]
            if body.vehicle_kind == "drone" and scenario["vehicle_kind"] == "rover":
                vehicle_kind = scenario["vehicle_kind"]
        if not waypoints:
            raise HTTPException(status_code=400, detail="At least one waypoint is required")
        mission = store.create_mission(
            name=body.name,
            scenario_id=scenario_id,
            vehicle_kind=vehicle_kind,
            waypoints=waypoints,
            notes=body.notes,
        )
        mission["start_battery_pct"] = body.start_battery_pct
        return mission

    @app.get("/api/missions")
    def missions() -> dict[str, Any]:
        return {"missions": store.list_missions()}

    @app.get("/api/missions/{mission_id}")
    def mission_detail(mission_id: str) -> dict[str, Any]:
        mission = store.get_mission(mission_id)
        if not mission:
            raise HTTPException(status_code=404, detail="Mission not found")
        mission["latest_frame"] = store.latest_frame(mission_id)
        mission["alerts"] = store.list_alerts(mission_id)
        return mission

    @app.post("/api/missions/{mission_id}/start")
    async def start_mission(mission_id: str) -> dict[str, Any]:
        mission = store.get_mission(mission_id)
        if not mission:
            raise HTTPException(status_code=404, detail="Mission not found")
        scenario_battery = 95.0
        if mission.get("scenario_id"):
            try:
                scenario_battery = float(
                    get_scenario(mission["scenario_id"]).get("start_battery_pct", 95.0)
                )
            except KeyError:
                pass
        await runtime.start(
            mission,
            on_frame=on_frame,
            on_alert=on_alert,
            start_battery_pct=scenario_battery,
        )
        return {"mission_id": mission_id, "status": "running", "synthetic": True}

    @app.post("/api/missions/{mission_id}/rth")
    def rth_mission(mission_id: str) -> dict[str, Any]:
        if not store.get_mission(mission_id):
            raise HTTPException(status_code=404, detail="Mission not found")
        ok = runtime.request_rth(mission_id)
        if not ok:
            raise HTTPException(status_code=409, detail="Mission is not running")
        return {"mission_id": mission_id, "command": "rth", "failsafe": "operator_rth"}

    @app.post("/api/missions/{mission_id}/abort")
    async def abort_mission(mission_id: str) -> dict[str, Any]:
        if not store.get_mission(mission_id):
            raise HTTPException(status_code=404, detail="Mission not found")
        await runtime.abort(mission_id)
        return {"mission_id": mission_id, "status": "aborted"}

    @app.post("/api/telemetry")
    async def ingest_telemetry(body: TelemetryIn) -> dict[str, Any]:
        mission = store.get_mission(body.mission_id)
        if not mission:
            # Allow the standalone simulator to create a stub mission.
            mission = store.create_mission(
                name="Ingested simulator mission",
                scenario_id=None,
                vehicle_kind=(body.vehicle or {}).get("kind") or "drone",
                waypoints=[],
                mission_id=body.mission_id,
            )
            store.set_mission_status(body.mission_id, "running", started=True)
        frame = body.model_dump()
        if not frame.get("frame_id"):
            import uuid

            frame["frame_id"] = str(uuid.uuid4())
        if not frame.get("timestamp_unix"):
            import time

            frame["timestamp_unix"] = time.time()
        frame["synthetic"] = True
        store.insert_frame(frame)
        await hub.broadcast({"type": "telemetry", "payload": frame})
        return {"stored": True, "frame_id": frame["frame_id"], "synthetic": True}

    @app.get("/api/telemetry")
    def telemetry(mission_id: str | None = None, limit: int = 200) -> dict[str, Any]:
        return {
            "frames": store.list_frames(mission_id=mission_id, limit=limit),
            "synthetic": True,
            "notice": "SYNTHETIC SAMPLE TELEMETRY",
        }

    @app.get("/api/telemetry/latest")
    def latest_telemetry(mission_id: str | None = None) -> dict[str, Any]:
        frame = store.latest_frame(mission_id)
        return {"frame": frame, "synthetic": True}

    @app.get("/api/alerts")
    def alerts(mission_id: str | None = None, include_acked: bool = True) -> dict[str, Any]:
        return {
            "alerts": store.list_alerts(mission_id=mission_id, include_acked=include_acked),
            "synthetic": True,
        }

    @app.post("/api/alerts/{alert_id}/ack")
    def ack_alert(alert_id: str, body: AlertAck | None = None) -> dict[str, Any]:
        stored = store.acknowledge_alert(alert_id)
        if not stored:
            raise HTTPException(status_code=404, detail="Alert not found")
        return stored

    @app.post("/api/triage")
    def triage(body: TriageRequest) -> dict[str, Any]:
        mission = store.get_mission(body.mission_id) if body.mission_id else None
        if body.mission_id and mission is None:
            raise HTTPException(status_code=404, detail="Mission not found")
        if mission is None:
            missions_list = store.list_missions()
            mission = missions_list[0] if missions_list else None
        mission_id = mission["mission_id"] if mission else None
        report = triage_mission(
            mission=mission,
            alerts=store.list_alerts(mission_id),
            latest_frame=store.latest_frame(mission_id),
            prompt=body.prompt,
        )
        return store.insert_triage(report)

    @app.websocket("/ws/live")
    async def live_socket(websocket: WebSocket) -> None:
        await hub.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            await hub.disconnect(websocket)
        except Exception:
            await hub.disconnect(websocket)

    if DASHBOARD_DIR.exists():
        assets = DASHBOARD_DIR / "css"
        scripts = DASHBOARD_DIR / "js"
        if assets.exists():
            app.mount("/css", StaticFiles(directory=assets), name="css")
        if scripts.exists():
            app.mount("/js", StaticFiles(directory=scripts), name="js")

        @app.get("/")
        def dashboard_index() -> FileResponse:
            return FileResponse(DASHBOARD_DIR / "index.html")

        @app.get("/favicon.ico")
        @app.get("/favicon.svg")
        def favicon() -> FileResponse:
            return FileResponse(DASHBOARD_DIR / "favicon.svg", media_type="image/svg+xml")

    return app


app = create_app()
