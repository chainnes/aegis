# Copy to config.py on the ESP32. REFERENCE STARTER CODE.
# The software MVP does not need this file.

WIFI_SSID = "your-ssid"
WIFI_PASSWORD = "your-password"

# Ground API from this repository
TELEMETRY_URL = "http://192.168.1.10:8000/api/telemetry"
MISSION_ID = "esp32-bench-mission"

# Optional MQTT. Leave blank to use HTTP only.
MQTT_BROKER = ""
MQTT_PORT = 1883
MQTT_TOPIC = "aegis/telemetry"

VEHICLE_ID = "AEGIS-ESP32-01"
HOME_LAT = 12.0000
HOME_LON = 122.0000
RTH_BATTERY_PCT = 25.0
SAMPLE_PERIOD_S = 1.0
