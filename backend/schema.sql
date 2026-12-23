-- AEGIS local SQLite schema.
-- All demo rows written by the simulator are synthetic sample data.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS missions (
    mission_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    scenario_id TEXT,
    vehicle_kind TEXT NOT NULL,
    status TEXT NOT NULL,
    waypoints_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    ended_at TEXT,
    synthetic INTEGER NOT NULL DEFAULT 1,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS telemetry_frames (
    frame_id TEXT PRIMARY KEY,
    mission_id TEXT NOT NULL,
    tick INTEGER NOT NULL,
    timestamp_unix REAL NOT NULL,
    payload_json TEXT NOT NULL,
    lat REAL,
    lon REAL,
    battery_pct REAL,
    mode TEXT,
    synthetic INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
);

CREATE INDEX IF NOT EXISTS idx_telemetry_mission_tick
    ON telemetry_frames (mission_id, tick);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    mission_id TEXT NOT NULL,
    frame_id TEXT,
    kind TEXT NOT NULL,
    severity TEXT NOT NULL,
    label TEXT NOT NULL,
    lat REAL,
    lon REAL,
    acknowledged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    synthetic INTEGER NOT NULL DEFAULT 1,
    payload_json TEXT,
    FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
);

CREATE INDEX IF NOT EXISTS idx_alerts_mission
    ON alerts (mission_id, created_at);

CREATE TABLE IF NOT EXISTS triage_reports (
    report_id TEXT PRIMARY KEY,
    mission_id TEXT,
    source TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    summary TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
