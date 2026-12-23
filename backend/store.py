"""Persistence for missions, telemetry frames, alerts, and triage reports."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self._lock = threading.Lock()

    def create_mission(
        self,
        *,
        name: str,
        scenario_id: str | None,
        vehicle_kind: str,
        waypoints: list[dict[str, Any]],
        notes: str | None = None,
        mission_id: str | None = None,
    ) -> dict[str, Any]:
        mission_id = mission_id or str(uuid.uuid4())
        created = utc_now()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO missions (
                    mission_id, name, scenario_id, vehicle_kind, status,
                    waypoints_json, created_at, synthetic, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    mission_id,
                    name,
                    scenario_id,
                    vehicle_kind,
                    "planned",
                    json.dumps(waypoints),
                    created,
                    notes,
                ),
            )
            self.conn.commit()
        return self.get_mission(mission_id)  # type: ignore[return-value]

    def list_missions(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM missions ORDER BY created_at DESC"
            ).fetchall()
        return [self._mission_row(row) for row in rows]

    def get_mission(self, mission_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM missions WHERE mission_id = ?", (mission_id,)
            ).fetchone()
        return self._mission_row(row) if row else None

    def set_mission_status(
        self,
        mission_id: str,
        status: str,
        *,
        started: bool = False,
        ended: bool = False,
    ) -> None:
        fields = ["status = ?"]
        values: list[Any] = [status]
        if started:
            fields.append("started_at = ?")
            values.append(utc_now())
        if ended:
            fields.append("ended_at = ?")
            values.append(utc_now())
        values.append(mission_id)
        with self._lock:
            self.conn.execute(
                f"UPDATE missions SET {', '.join(fields)} WHERE mission_id = ?",
                values,
            )
            self.conn.commit()

    def insert_frame(self, frame: dict[str, Any]) -> None:
        vehicle = frame.get("vehicle") or {}
        with self._lock:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO telemetry_frames (
                    frame_id, mission_id, tick, timestamp_unix, payload_json,
                    lat, lon, battery_pct, mode, synthetic
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    frame["frame_id"],
                    frame["mission_id"],
                    int(frame.get("tick", 0)),
                    float(frame.get("timestamp_unix") or 0.0),
                    json.dumps(frame),
                    vehicle.get("lat"),
                    vehicle.get("lon"),
                    vehicle.get("battery_pct"),
                    vehicle.get("mode"),
                ),
            )
            self.conn.commit()

    def list_frames(
        self, mission_id: str | None = None, limit: int = 200
    ) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 2000))
        with self._lock:
            if mission_id:
                rows = self.conn.execute(
                    """
                    SELECT payload_json FROM telemetry_frames
                    WHERE mission_id = ?
                    ORDER BY tick DESC LIMIT ?
                    """,
                    (mission_id, limit),
                ).fetchall()
            else:
                rows = self.conn.execute(
                    """
                    SELECT payload_json FROM telemetry_frames
                    ORDER BY timestamp_unix DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        frames = [json.loads(row["payload_json"]) for row in rows]
        frames.reverse()
        return frames

    def latest_frame(self, mission_id: str | None = None) -> dict[str, Any] | None:
        frames = self.list_frames(mission_id=mission_id, limit=1)
        return frames[-1] if frames else None

    def insert_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        alert_id = alert.get("alert_id") or str(uuid.uuid4())
        created = alert.get("created_at") or utc_now()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO alerts (
                    alert_id, mission_id, frame_id, kind, severity, label,
                    lat, lon, acknowledged, created_at, synthetic, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?)
                """,
                (
                    alert_id,
                    alert["mission_id"],
                    alert.get("frame_id"),
                    alert["kind"],
                    alert["severity"],
                    alert["label"],
                    alert.get("lat"),
                    alert.get("lon"),
                    created,
                    json.dumps(alert),
                ),
            )
            self.conn.commit()
        stored = dict(alert)
        stored["alert_id"] = alert_id
        stored["created_at"] = created
        stored["acknowledged"] = False
        stored["synthetic"] = True
        return stored

    def list_alerts(
        self, mission_id: str | None = None, include_acked: bool = True
    ) -> list[dict[str, Any]]:
        clauses = []
        values: list[Any] = []
        if mission_id:
            clauses.append("mission_id = ?")
            values.append(mission_id)
        if not include_acked:
            clauses.append("acknowledged = 0")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            rows = self.conn.execute(
                f"SELECT * FROM alerts {where} ORDER BY created_at DESC",
                values,
            ).fetchall()
        return [self._alert_row(row) for row in rows]

    def acknowledge_alert(self, alert_id: str) -> dict[str, Any] | None:
        with self._lock:
            self.conn.execute(
                "UPDATE alerts SET acknowledged = 1 WHERE alert_id = ?", (alert_id,)
            )
            self.conn.commit()
            row = self.conn.execute(
                "SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)
            ).fetchone()
        return self._alert_row(row) if row else None

    def recent_alert_keys(self, mission_id: str, limit: int = 40) -> set[tuple[str, str]]:
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT kind, label FROM alerts
                WHERE mission_id = ?
                ORDER BY created_at DESC LIMIT ?
                """,
                (mission_id, limit),
            ).fetchall()
        return {(row["kind"], row["label"]) for row in rows}

    def insert_triage(self, report: dict[str, Any]) -> dict[str, Any]:
        report_id = report.get("report_id") or str(uuid.uuid4())
        created = utc_now()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO triage_reports (
                    report_id, mission_id, source, recommendation, summary,
                    payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_id,
                    report.get("mission_id"),
                    report["source"],
                    report["recommendation"],
                    report["summary"],
                    json.dumps(report),
                    created,
                ),
            )
            self.conn.commit()
        stored = dict(report)
        stored["report_id"] = report_id
        stored["created_at"] = created
        return stored

    @staticmethod
    def _mission_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "mission_id": row["mission_id"],
            "name": row["name"],
            "scenario_id": row["scenario_id"],
            "vehicle_kind": row["vehicle_kind"],
            "status": row["status"],
            "waypoints": json.loads(row["waypoints_json"]),
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "synthetic": bool(row["synthetic"]),
            "notes": row["notes"],
            "notice": "SYNTHETIC SAMPLE MISSION" if row["synthetic"] else None,
        }

    @staticmethod
    def _alert_row(row: sqlite3.Row) -> dict[str, Any]:
        payload = json.loads(row["payload_json"]) if row["payload_json"] else {}
        payload.update(
            {
                "alert_id": row["alert_id"],
                "mission_id": row["mission_id"],
                "frame_id": row["frame_id"],
                "kind": row["kind"],
                "severity": row["severity"],
                "label": row["label"],
                "lat": row["lat"],
                "lon": row["lon"],
                "acknowledged": bool(row["acknowledged"]),
                "created_at": row["created_at"],
                "synthetic": bool(row["synthetic"]),
            }
        )
        return payload
