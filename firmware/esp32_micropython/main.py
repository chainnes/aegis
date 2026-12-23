# AEGIS ESP32 MicroPython companion sketch
# REFERENCE STARTER CODE — not flight-certified, not required for the MVP.
#
# Reads placeholder sensor values (replace with real drivers), applies a
# simple low-battery flag, and POSTs a telemetry frame to the AEGIS API.
# Motor control stays on the flight controller.

import time

try:
    import ujson as json
except ImportError:
    import json

try:
    import network
    import urequests as requests
except ImportError:
    network = None
    requests = None

try:
    from config import (
        HOME_LAT,
        HOME_LON,
        MISSION_ID,
        RTH_BATTERY_PCT,
        SAMPLE_PERIOD_S,
        TELEMETRY_URL,
        VEHICLE_ID,
        WIFI_PASSWORD,
        WIFI_SSID,
    )
except ImportError:
    WIFI_SSID = ""
    WIFI_PASSWORD = ""
    TELEMETRY_URL = "http://127.0.0.1:8000/api/telemetry"
    MISSION_ID = "esp32-bench-mission"
    VEHICLE_ID = "AEGIS-ESP32-01"
    HOME_LAT = 12.0000
    HOME_LON = 122.0000
    RTH_BATTERY_PCT = 25.0
    SAMPLE_PERIOD_S = 1.0

from mavlink_lite import pack_heartbeat


def connect_wifi():
    if network is None or not WIFI_SSID:
        print("Wi-Fi skipped (reference starter / no credentials)")
        return False
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    sta.connect(WIFI_SSID, WIFI_PASSWORD)
    for _ in range(40):
        if sta.isconnected():
            print("Wi-Fi connected", sta.ifconfig())
            return True
        time.sleep(0.25)
    print("Wi-Fi failed")
    return False


def read_battery_pct():
    # Replace with an ADC divider or flight-controller SYS_STATUS reading.
    return 78.0


def read_gps():
    # Replace with GNSS UART or MAVLink GLOBAL_POSITION_INT.
    return {"lat": HOME_LAT, "lon": HOME_LON, "alt_m": 42.0}


def read_air():
    # Replace with a PM2.5 / CO2 driver.
    return {"air_pm25_ugm3": 12.0, "air_co2_ppm": 420.0, "air_voc_index": 21.0}


def read_thermal():
    # Replace with MLX90614 or flight thermal camera stats.
    return {"thermal_canopy_c": 27.5, "thermal_hotspot_c": 28.0}


def read_canopy():
    # Replace with a multispectral / NDVI payload.
    return {"canopy_ndvi": 0.72, "canopy_cover_pct": 80.0}


def build_frame(tick, battery_pct):
    gps = read_gps()
    failsafe = battery_pct <= RTH_BATTERY_PCT
    sensors = {}
    sensors.update(read_air())
    sensors.update(read_thermal())
    sensors.update(read_canopy())
    sensors["anomalies"] = []
    sensors["synthetic"] = False
    return {
        "mission_id": MISSION_ID,
        "tick": tick,
        "timestamp_unix": time.time(),
        "vehicle": {
            "vehicle_id": VEHICLE_ID,
            "kind": "drone",
            "lat": gps["lat"],
            "lon": gps["lon"],
            "alt_m": gps["alt_m"],
            "battery_pct": battery_pct,
            "mode": "rth" if failsafe else "idle",
            "link_ok": True,
            "failsafe_active": failsafe,
            "failsafe_reason": "low_battery" if failsafe else None,
        },
        "sensors": sensors,
        "failsafe": {
            "active": failsafe,
            "reason": "low_battery" if failsafe else None,
            "link_ok": True,
        },
        "synthetic": False,
        "notice": "Hardware frame from reference starter code",
    }


def post_frame(frame):
    if requests is None:
        print(json.dumps(frame))
        return
    try:
        response = requests.post(
            TELEMETRY_URL,
            data=json.dumps(frame),
            headers={"Content-Type": "application/json"},
        )
        print("POST", response.status_code)
        response.close()
    except Exception as exc:
        print("telemetry post failed", exc)


def main():
    print("AEGIS ESP32 starter — props off, bench use only")
    connect_wifi()
    tick = 0
    seq = 0
    while True:
        heartbeat = pack_heartbeat(seq=seq)
        print("MAVLink HEARTBEAT bytes", len(heartbeat))
        seq = (seq + 1) & 0xFF
        battery = read_battery_pct()
        frame = build_frame(tick, battery)
        if frame["failsafe"]["active"]:
            print("Low battery flag set — flight controller should RTL")
        post_frame(frame)
        tick += 1
        time.sleep(SAMPLE_PERIOD_S)


if __name__ == "__main__":
    main()
