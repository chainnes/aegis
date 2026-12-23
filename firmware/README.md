# AEGIS firmware (reference starter)

This folder is **reference starter code and architecture notes**. It is not flight-certified, not a production autopilot, and not a substitute for ArduPilot, PX4, or a licensed remote-pilot workflow.

The local AEGIS MVP does **not** require this firmware. The Python simulator produces labeled synthetic telemetry with zero hardware.

## Contents

| Path | Purpose |
| --- | --- |
| `ARCHITECTURE.md` | Edge, radio, MAVLink, and safety blueprint |
| `esp32_micropython/boot.py` | Boot banner |
| `esp32_micropython/config.example.py` | Copy to `config.py` on the device |
| `esp32_micropython/mavlink_lite.py` | Tiny MAVLink v1 heartbeat packer for bring-up |
| `esp32_micropython/main.py` | ESP32 MicroPython sketch: sensors, failsafe flags, HTTP/MQTT telemetry |

## Intended hardware (future, not required)

- ESP32 DevKit for a sensor node or companion computer
- Flight controller speaking MAVLink (Pixhawk-class) for a real drone
- Optional air (PM2.5), thermal (MLX90614 or equivalent), and canopy/NDVI sensors
- Optional MQTT broker on the ground station

## Safety

- Keep props off during bench tests.
- Treat return-to-home as a last resort handled by the flight controller, not by this sketch alone.
- Do not fly BVLOS or over people based on this repository.
