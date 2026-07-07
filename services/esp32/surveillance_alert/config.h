// =============================================================================
// config.h — ESP32 advanced alert node (V2)
// =============================================================================
#ifndef SURVEILLANCE_CONFIG_H
#define SURVEILLANCE_CONFIG_H

#define WIFI_SSID        "DJAWEB_E4FC0"
#define WIFI_PASSWORD    "DjaWeb@2026!Net#"

#define MQTT_HOST        "192.168.1.6"           // PyroEye server IP (this PC's current Wi-Fi IP)
#define MQTT_PORT        1883
#define MQTT_CLIENT_ID   "esp32-alert-01"
#define MQTT_USERNAME    ""
#define MQTT_PASSWORD    ""

// ---- Topics (V2) ----
#define TOPIC_PERSON     "alert/person"
#define TOPIC_VEHICLE    "alert/vehicle"
#define TOPIC_INTRUSION  "alert/intrusion"
#define TOPIC_FIRE       "alert/fire"           // critical — triggers CRITICAL_ALARM
#define TOPIC_SMOKE      "alert/smoke"          // critical — triggers CRITICAL_ALARM
#define TOPIC_LIVE       "alert/live"           // real-time presence -> immediate beep
#define TOPIC_CONTROL    "alert/control"        // remote mute / test
#define TOPIC_STATUS     "system/status"

// ---- Environmental sensor publish topics (Fire Safety subsystem) ----
#define TOPIC_SENSOR_DHT   "sensor/dht"          // {"id":..,"temp":..,"humidity":..}
#define TOPIC_SENSOR_FLAME "sensor/flame"        // {"id":..,"flame":true|false}
#define TOPIC_SENSOR_GAS   "sensor/gas"          // {"id":..,"gas":<value>}
// Sensor identity reported to the Environmental Sensor service.
#define SENSOR_UID         MQTT_CLIENT_ID

// ---- Hardware pins (ESP32-C3 — matches the actual board wiring) ----
#define PIN_BUZZER       3    // active buzzer signal
#define PIN_DHT          4    // DHT11 temperature/humidity sensor
#define PIN_LED_R        5    // RGB LED red   } common-anode RGB LED:
#define PIN_LED_G        6    // RGB LED green } ACTIVE-LOW (write LOW = colour ON)
#define PIN_LED_B        7    // RGB LED blue  }
#define DHT_TYPE         DHT11

// ---- Future fire-safety sensors (ADDITIVE, default OFF) ----
// These default to disabled so reflashing the current board changes NOTHING.
// Wire the sensor, set the flag to 1, pick a free GPIO (C3 has GPIO0-21; pins
// 3-7 are taken above; GPIO0/1/2/10 and ADC-capable GPIO0-4 are good choices),
// then reflash. Each enabled sensor publishes telemetry AND raises the node's
// highest-priority local alarm (same CRITICAL_ALARM as a camera-detected fire).
#define ENABLE_FLAME_SENSOR   0      // digital flame sensor (KY-026 / IR flame)
#define PIN_FLAME             10     // digital input (used only if enabled)
#define FLAME_ACTIVE_LOW      1      // most flame modules pull LOW when flame seen

#define ENABLE_GAS_SENSOR     0      // analog MQ-2/MQ-135 gas/smoke sensor
#define PIN_GAS               0      // ADC-capable GPIO (used only if enabled)
#define GAS_ALARM_RAW         2200   // raw ADC (0-4095) threshold for local alarm
#define SENSOR_PUBLISH_MS     5000   // flame/gas telemetry publish interval

// ---- Heat-based fire detection (local, via DHT11) ----
// If the sensor reads above this temperature, the node raises a local critical
// alarm even before the camera AI sees flames/smoke. Set high to avoid nuisance.
#define HEAT_ALARM_C          50.0

// ---- Timing (ms) ----
#define WIFI_RETRY_MS         5000
#define MQTT_RETRY_MS         3000
#define HEARTBEAT_MS          15000
#define DHT_READ_MS           2000

#endif
