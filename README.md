# AEGIS

**Angelic Environmental Guardians and Information Service**

A robotics, IoT, and autonomous environmental-monitoring drone platform MVP. AEGIS combines a synthetic patrol simulator, a FastAPI mission backend, a Mission Control dashboard, and a labeled hardware/firmware blueprint.

This repository runs **out of the box with zero spend and no hardware**. Every demo track, GPS point, and sensor reading is **synthetic sample data**.

## Architecture

```
┌──────────────────────────┐     HTTP / optional MQTT      ┌─────────────────────────────┐
│ Python edge simulator    │ ─────────────────────────────► │ FastAPI backend             │
│ drone/rover, waypoints,  │                               │ SQLite mission store        │
│ battery, air/thermal/    │ ◄──── WebSocket live feed ──── │ alerts + AI triage          │
│ canopy sensors, RTH      │                               │ Supabase schema ready       │
└──────────────────────────┘                               └──────────────┬──────────────┘
                                                                          │
                                                               HTML + vanilla JS
                                                                          │
                                                           ┌──────────────▼──────────────┐
                                                           │ Mission Control dashboard   │
                                                           │ Cloudflare Pages compatible │
                                                           └─────────────────────────────┘

firmware/  →  ESP32 / MAVLink / MicroPython reference starter (not required to run the MVP)
```

| Layer | Location | Role |
| --- | --- | --- |
| Simulator | `simulator/` | Autonomous patrol drone or rover, GPS waypoints, battery model, air/thermal/canopy anomaly sensors, return-to-home failsafe, HTTP / WebSocket / optional MQTT telemetry |
| Backend | `backend/` | FastAPI + SQLite for missions, telemetry frames, and alerts. Optional OpenAI-compatible LLM triage with a deterministic offline fallback |
| Dashboard | `dashboard/` | Static HTML/CSS/JS mission planner, live synthetic map, failsafe status, alert feed |
| Firmware | `firmware/` | Architecture notes and ESP32 MicroPython / MAVLink starter, clearly labeled as reference code |
| Schema | `backend/schema.sql`, `backend/supabase_schema.sql` | Local SQLite plus a ready-to-apply Supabase/Postgres schema |

## Quickstart

Python 3.11+ is required.

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest -q
python3 -m backend
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

1. Load a synthetic scenario such as **Thermal hotspot survey** or **Low battery return-to-home**.
2. Click **Start mission**.
3. Watch the live map, battery, sensors, failsafe pill, and alert feed.
4. Use **Return to home** or **Run triage** at any time.

Standalone simulator (newline-delimited JSON on stdout):

```bash
python3 -m simulator --list
python3 -m simulator --scenario canopy-patrol --ticks 40
python3 -m simulator --scenario thermal-hotspot --http http://127.0.0.1:8000/api/telemetry
```

Optional MQTT publish (only if you already run a broker):

```bash
export AEGIS_MQTT_BROKER=127.0.0.1
python3 -m simulator --scenario canopy-patrol --mqtt
```

## Synthetic scenarios

| ID | What it demonstrates |
| --- | --- |
| `canopy-patrol` | Nominal drone loop |
| `thermal-hotspot` | Canopy heat anomaly |
| `air-quality-plume` | Rover pass through a PM2.5 plume |
| `canopy-stress` | NDVI / canopy-cover drop |
| `low-battery-rth` | Battery failsafe return-to-home |
| `link-loss-rth` | Command-link loss return-to-home |

Coordinates sit on the fictional **AEGIS Synthetic Reserve** (`12.0000, 122.0000`). They are not a real protected area.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness |
| GET | `/api/scenarios` | Synthetic scenario catalog |
| POST | `/api/missions` | Create a mission |
| POST | `/api/missions/{id}/start` | Run the in-process simulator |
| POST | `/api/missions/{id}/rth` | Operator return-to-home |
| POST | `/api/missions/{id}/abort` | Abort and recover |
| POST | `/api/telemetry` | Ingest a simulator or firmware frame |
| GET | `/api/telemetry` | Mission frames |
| GET | `/api/alerts` | Environmental and failsafe alerts |
| POST | `/api/triage` | Mission-triage assistant |
| WS | `/ws/live` | Live telemetry and alerts |

## AI mission triage

If `AEGIS_LLM_API_KEY` is set, the backend calls an OpenAI-compatible chat completions endpoint. If the key is missing or the call fails, AEGIS uses a deterministic offline fallback. The fallback is the default for this MVP so the stack stays free to run.

Copy `.env.example` if you want local overrides. Do not commit secrets.

## Cloudflare Pages

The dashboard is static and Pages-compatible:

- Publish directory: `dashboard`
- Build command: none
- If the API is hosted elsewhere, open the Pages URL with `?api=https://your-api.example` or set `window.AEGIS_API_BASE`

When the API is unreachable, the dashboard falls back to an in-browser synthetic simulator so the UI still demonstrates the map, planner, failsafe, and alerts.

## Supabase

Local runs use SQLite at `data/aegis.db`. To prepare a hosted store, apply `backend/supabase_schema.sql` in the Supabase SQL editor. The MVP does not require a Supabase project.

## Firmware

Read `firmware/README.md` before flashing anything. The ESP32 sketches are **reference starter code**, not a flight stack.

## Tests

```bash
python3 -m pytest -q
```

Tests cover geodesy, waypoint flight, sensor anomalies, return-to-home failsafes, API persistence, offline triage, dashboard assets, and the MAVLink heartbeat packer.

## Safety and labeling

- Demo data is synthetic and labeled in the UI, API, and simulator output.
- Triage is decision support, not flight authorization.
- Do not attach this MVP to a real aircraft without a proper autopilot, failsafes, and legal operating authority.

---

## Portfolio summary

**AEGIS Sensor & Microgrid Sandbox** is listed on [charlenecordero.com/portfolio](https://charlenecordero.com/portfolio) under **Robotics & IoT**.

Drop virtual solar, soil, rain, and air sensors on a map, then simulate a storm or drought.

- **Portfolio status:** Concept
- **Live demo:** None published yet
- **Portfolio tags:** Sensors, Microgrid, Simulation
- **Note:** The portfolio lists this project as a concept. Any code in this repository is an early prototype or related groundwork, not a finished product.

## Features

- Sensor and vehicle simulation
- Synthetic scenarios
- AI mission triage
- Dashboard and ESP32 firmware example

## Tech stack

- Sensors
- Microgrid
- Simulation

## Usage

1. Start the backend and simulator.
2. Open the dashboard and run a scenario.

## Project structure

Top-level files and folders:

```
.env.example
.gitignore
Makefile
README.md
backend/
dashboard/
firmware/
pytest.ini
requirements.txt
scripts/
simulator/
tests/
```

## Roadmap

- Place virtual solar, soil, rain, and air sensors on a map and simulate storms or droughts, as described on the portfolio
- Public demo deployment

## License

No license file is included yet. Until one is added, all rights are reserved by the author. Ask before reusing the code or content.
