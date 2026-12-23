# AEGIS hardware and firmware architecture

Reference blueprint for a later hardware revision. The current MVP uses the Python simulator.

## Layers

```
[Air / thermal / canopy sensors] 
        |  I2C / UART / analog
[ESP32 companion or sensor node]  -- MicroPython starter in this folder
        |  Wi-Fi MQTT or HTTP
        |  UART MAVLink to flight controller
[Flight controller]  -- ArduPilot / PX4, not bundled here
        |  telemetry radio or LTE (future)
[Ground API: FastAPI + SQLite]  -- this repository
        |  WebSocket
[Mission Control dashboard]
```

## Roles

1. **Flight controller** owns attitude, waypoint navigation, geofence, and the certified return-to-home failsafe.
2. **ESP32 companion** reads environmental sensors, stamps GPS from the flight controller or an onboard GNSS module, and publishes telemetry frames that match the backend schema.
3. **Ground API** stores mission logs, frames, and anomaly alerts. The AI triage assistant never arms motors.
4. **Dashboard** plans waypoints and displays failsafe state. Operator return-to-home is a request to the vehicle, not a direct PWM command from the browser.

## Telemetry frame (minimum)

```json
{
  "mission_id": "uuid",
  "tick": 12,
  "vehicle": {
    "lat": 12.0001,
    "lon": 122.0002,
    "alt_m": 58.0,
    "battery_pct": 81.2,
    "mode": "patrol",
    "link_ok": true
  },
  "sensors": {
    "air_pm25_ugm3": 12.4,
    "thermal_hotspot_c": 28.1,
    "canopy_ndvi": 0.73
  },
  "synthetic": false
}
```

Hardware frames should set `synthetic` to `false`. Simulator frames always set `synthetic` to `true`.

## Failsafe policy (target)

| Trigger | Flight controller | Companion node | Ground |
| --- | --- | --- | --- |
| Low battery | RTL / land | Publish failsafe flag | Alert + triage |
| RC / command link loss | RTL | Mark `link_ok=false` | Alert |
| Geofence breach | Brake / RTL | Log event | Alert |
| Sensor bus fault | Continue flight | Publish degraded sensors | Warning |

## MAVLink

The starter `mavlink_lite.py` packs a MAVLink v1 `HEARTBEAT` for bench bring-up. A real integration should use a maintained library and the flight controller's existing telemetry stream (`GLOBAL_POSITION_INT`, `SYS_STATUS`, `BATTERY_STATUS`).

## Power and environment

- Isolate the companion 3.3 V rail from motor noise.
- Sample air sensors away from prop wash when possible.
- Log calibration coefficients with each mission.

## Out of scope for this MVP

- Real radio drivers
- Motor mixing
- Computer vision
- Paid cloud IoT cores
