// =============================================================================
// surveillance_alert.ino — PyroEye ESP32-C3 alert node (V2)
//
// Hardware (ESP32-C3):
//   GPIO3  buzzer (active)        GPIO4  DHT11 temp/humidity
//   GPIO5/6/7  RGB LED (R/G/B), COMMON-ANODE / ACTIVE-LOW (write LOW = colour on)
//
// Alert mapping (driven by MQTT alerts from the PyroEye backend):
//   PERSON     -> yellow blink + buzzer beep
//   VEHICLE    -> blue + short buzz
//   INTRUSION  -> red siren + buzzer warble (until cleared)
//   FIRE/SMOKE -> red fast flash + fast buzzer (CRITICAL, until cleared)
//   OFFLINE    -> red slow flash (no buzzer)
//   idle/armed -> green steady
//
// Also reads the DHT11: publishes temp/humidity and raises a LOCAL critical
// alarm if temperature exceeds HEAT_ALARM_C (heat-based fire detection).
//
// Remote control via alert/control:
//   {"command":"mute","value":true|false}
//   {"command":"test","pattern":"person|vehicle|siren|fire|offline"}
//
// Non-blocking pattern state machine (millis()) so WiFi/MQTT never stalls alerts.
// Requires: PubSubClient, ArduinoJson, DHT sensor library.
// =============================================================================
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include "config.h"

WiFiClient   espClient;
PubSubClient mqtt(espClient);
DHT          dht(PIN_DHT, DHT_TYPE);

enum Pattern { NONE, BLINK, SHORT_BUZZ, SIREN, RED_FLASH, CRITICAL_ALARM, PERSON_BEEP, FIRE_BEEP };

Pattern       active        = NONE;
unsigned long patternUntil  = 0;   // 0 = run until cleared
unsigned long patternStart  = 0;
unsigned long lastStep      = 0;
bool          stepState     = false;
bool          muted         = false;

unsigned long lastWifiAttempt = 0;
unsigned long lastMqttAttempt = 0;
unsigned long lastHeartbeat   = 0;
unsigned long lastDhtRead     = 0;

float temperature = 0;
float humidity    = 0;
bool  heatAlarm   = false;         // latched local over-temp alarm

// -----------------------------------------------------------------------------
// RGB LED — common-anode, ACTIVE-LOW. setRGB(1,0,0) = red ON.
void setRGB(bool r, bool g, bool b) {
  digitalWrite(PIN_LED_R, !r);
  digitalWrite(PIN_LED_G, !g);
  digitalWrite(PIN_LED_B, !b);
}

void buzzer(bool on) {
  digitalWrite(PIN_BUZZER, (on && !muted) ? HIGH : LOW);
}

void allOff() {
  setRGB(0, 0, 0);
  buzzer(false);
  stepState = false;
}

// Steady "idle" colour shown when no pattern is running.
void showIdle() {
  setRGB(0, 1, 0);   // green = armed & connected
  buzzer(false);
}

void startPattern(Pattern p, unsigned long durationMs) {
  active = p;
  patternStart = millis();
  patternUntil = durationMs ? (millis() + durationMs) : 0;
  lastStep = millis();
  allOff();
  Serial.printf("[ALERT] pattern=%d dur=%lu muted=%d\n", p, durationMs, muted);
}

// Non-blocking pattern driver.
void servicePattern() {
  unsigned long now = millis();

  if (active == NONE) { showIdle(); return; }

  if (patternUntil && now >= patternUntil) {
    active = NONE;
    allOff();
    return;
  }

  switch (active) {
    case BLINK:                       // person: yellow blink + beep ~250ms
      if (now - lastStep >= 250) { lastStep = now; stepState = !stepState;
        setRGB(stepState, stepState, 0);     // yellow
        buzzer(stepState); }
      break;

    case PERSON_BEEP: {               // person: clear "beep-beep" per detection
      unsigned long el = now - patternStart;
      bool on = (el < 150) || (el >= 280 && el < 430);  // beep, pause, beep
      setRGB(on, on, 0);              // yellow flashes with the beeps
      buzzer(on);
      break;
    }

    case FIRE_BEEP: {                 // fire/smoke: one "beep-beep" per detection,
      unsigned long el = now - patternStart;            // same as person but RED.
      bool on = (el < 150) || (el >= 280 && el < 430);  // beep, pause, beep
      setRGB(on, 0, 0);              // red flashes with the beeps
      buzzer(on);
      break;
    }

    case SHORT_BUZZ:                  // vehicle: blue + steady short buzz
      setRGB(0, 0, 1);
      buzzer(true);
      break;

    case SIREN:                       // intrusion: red warble + buzzer
      if (now - lastStep >= 120) { lastStep = now; stepState = !stepState;
        setRGB(stepState, 0, 0);
        buzzer(stepState); }
      break;

    case RED_FLASH:                   // offline: slow red flash, no buzzer
      if (now - lastStep >= 600) { lastStep = now; stepState = !stepState;
        setRGB(stepState, 0, 0);
        buzzer(false); }
      break;

    case CRITICAL_ALARM:              // fire/smoke: fast red flash + fast buzzer
      if (now - lastStep >= 80) { lastStep = now; stepState = !stepState;
        setRGB(stepState, 0, 0);
        buzzer(stepState); }
      break;

    default: break;
  }
}

// -----------------------------------------------------------------------------
void handleControl(const char* json) {
  StaticJsonDocument<192> doc;
  if (deserializeJson(doc, json)) return;
  const char* cmd = doc["command"] | "";
  if (strcmp(cmd, "mute") == 0) {
    muted = doc["value"] | false;
    if (muted) buzzer(false);
    Serial.printf("[CTRL] muted=%d\n", muted);
  } else if (strcmp(cmd, "test") == 0) {
    const char* p = doc["pattern"] | "siren";
    if (!strcmp(p, "person"))        startPattern(PERSON_BEEP, 500);
    else if (!strcmp(p, "vehicle"))  startPattern(SHORT_BUZZ, 800);
    else if (!strcmp(p, "offline"))  startPattern(RED_FLASH, 5000);
    else if (!strcmp(p, "fire"))     startPattern(FIRE_BEEP, 500);
    else startPattern(SIREN, 4000);
  }
}

void onMqttMessage(char* topic, byte* payload, unsigned int length) {
  char buf[512];
  unsigned int n = length < sizeof(buf) - 1 ? length : sizeof(buf) - 1;
  memcpy(buf, payload, n); buf[n] = '\0';

  if (strcmp(topic, TOPIC_CONTROL) == 0) {
    handleControl(buf);
  } else if (strcmp(topic, TOPIC_PERSON) == 0) {
    // One clear "beep-beep" per confirmed detection (matches the app's person
    // counter incrementing by 1) — not a continuous alarm.
    startPattern(PERSON_BEEP, 500);
  } else if (strcmp(topic, TOPIC_VEHICLE) == 0) {
    startPattern(SHORT_BUZZ, 800);
  } else if (strcmp(topic, TOPIC_INTRUSION) == 0) {
    startPattern(SIREN, 0);
  } else if (strcmp(topic, TOPIC_FIRE) == 0 || strcmp(topic, TOPIC_SMOKE) == 0) {
    // One clear RED "beep-beep" per detection — same UX as person/vehicle, NOT a
    // latching alarm. (Local heat/flame/gas hardware alarms still use CRITICAL_ALARM.)
    startPattern(FIRE_BEEP, 500);
  } else if (strcmp(topic, TOPIC_STATUS) == 0) {
    StaticJsonDocument<192> doc;
    if (!deserializeJson(doc, buf)) {
      bool online = doc["online"] | true;
      const char* comp = doc["component"] | "";
      if ((!online) && (!strcmp(comp, "backend") || !strcmp(comp, "camera"))) {
        startPattern(RED_FLASH, 0);
      }
    }
  }
}

// -----------------------------------------------------------------------------
void ensureWifi() {
  if (WiFi.status() == WL_CONNECTED) return;
  unsigned long now = millis();
  if (now - lastWifiAttempt < WIFI_RETRY_MS) return;
  lastWifiAttempt = now;
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.println("[WIFI] connecting...");
}

void ensureMqtt() {
  if (WiFi.status() != WL_CONNECTED || mqtt.connected()) return;
  unsigned long now = millis();
  if (now - lastMqttAttempt < MQTT_RETRY_MS) return;
  lastMqttAttempt = now;

  bool ok = (strlen(MQTT_USERNAME) > 0)
              ? mqtt.connect(MQTT_CLIENT_ID, MQTT_USERNAME, MQTT_PASSWORD)
              : mqtt.connect(MQTT_CLIENT_ID);
  if (ok) {
    Serial.println("[MQTT] connected");
    mqtt.subscribe(TOPIC_PERSON, 1);
    mqtt.subscribe(TOPIC_VEHICLE, 1);
    mqtt.subscribe(TOPIC_INTRUSION, 1);
    mqtt.subscribe(TOPIC_FIRE, 1);
    mqtt.subscribe(TOPIC_SMOKE, 1);
    mqtt.subscribe(TOPIC_CONTROL, 1);
    mqtt.subscribe(TOPIC_STATUS, 1);
    mqtt.publish(TOPIC_STATUS, "{\"component\":\"esp32\",\"online\":true}", true);
  } else {
    Serial.printf("[MQTT] failed rc=%d\n", mqtt.state());
  }
}

void readDht() {
  unsigned long now = millis();
  if (now - lastDhtRead < DHT_READ_MS) return;
  lastDhtRead = now;

  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) return;
  temperature = t;
  humidity = h;
  Serial.printf("[DHT11] temp=%.1fC hum=%.1f%%\n", temperature, humidity);

  // Publish for the platform (retained so the app/backend can read latest).
  // Includes "id" so the Environmental Sensor service keys per-node; older
  // consumers that read "component" still work unchanged.
  if (mqtt.connected()) {
    char msg[128];
    snprintf(msg, sizeof(msg),
             "{\"id\":\"%s\",\"component\":\"esp32\",\"temp\":%.1f,\"humidity\":%.1f}",
             SENSOR_UID, temperature, humidity);
    mqtt.publish(TOPIC_SENSOR_DHT, msg, true);
  }

  // Local heat-based fire detection: raise a critical alarm above threshold.
  if (temperature >= HEAT_ALARM_C && !heatAlarm) {
    heatAlarm = true;
    Serial.println("[HEAT] over-temperature -> CRITICAL");
    if (mqtt.connected())
      mqtt.publish(TOPIC_FIRE,
        "{\"camera_id\":0,\"object_type\":\"fire\",\"confidence\":1.0,\"critical\":true,\"source\":\"esp32-heat\"}");
    startPattern(CRITICAL_ALARM, 0);
  } else if (temperature < (HEAT_ALARM_C - 5.0) && heatAlarm) {
    heatAlarm = false;                 // clear with 5°C hysteresis
    if (active == CRITICAL_ALARM) { active = NONE; allOff(); }
  }
}

// -----------------------------------------------------------------------------
// Future fire-safety sensors (flame + gas). Compiled out entirely unless the
// corresponding ENABLE_* flag is set in config.h, so the current board is
// unaffected. When enabled: publishes telemetry (sensor/flame, sensor/gas) AND
// raises the node's highest-priority local alarm — the same CRITICAL_ALARM as a
// camera-detected fire — the instant a flame/gas threshold is crossed.
void readSensors() {
#if ENABLE_FLAME_SENSOR || ENABLE_GAS_SENSOR
  static unsigned long lastSensorPublish = 0;
  static bool flameLatch = false;
  static bool gasLatch = false;
  unsigned long now = millis();

#if ENABLE_FLAME_SENSOR
  int raw = digitalRead(PIN_FLAME);
  bool flame = FLAME_ACTIVE_LOW ? (raw == LOW) : (raw == HIGH);
  if (flame && !flameLatch) {
    flameLatch = true;
    Serial.println("[FLAME] flame detected -> CRITICAL");
    startPattern(CRITICAL_ALARM, 0);
  } else if (!flame && flameLatch) {
    flameLatch = false;
    if (active == CRITICAL_ALARM && !heatAlarm && !gasLatch) { active = NONE; allOff(); }
  }
#endif

#if ENABLE_GAS_SENSOR
  int gas = analogRead(PIN_GAS);
  if (gas >= GAS_ALARM_RAW && !gasLatch) {
    gasLatch = true;
    Serial.printf("[GAS] over-threshold %d -> CRITICAL\n", gas);
    startPattern(CRITICAL_ALARM, 0);
  } else if (gas < (GAS_ALARM_RAW - 200) && gasLatch) {
    gasLatch = false;                  // clear with hysteresis
    if (active == CRITICAL_ALARM && !heatAlarm && !flameLatch) { active = NONE; allOff(); }
  }
#endif

  // Periodic telemetry for the Environmental Sensor service.
  if (mqtt.connected() && now - lastSensorPublish >= SENSOR_PUBLISH_MS) {
    lastSensorPublish = now;
    char msg[96];
#if ENABLE_FLAME_SENSOR
    snprintf(msg, sizeof(msg), "{\"id\":\"%s\",\"flame\":%s}",
             SENSOR_UID, flameLatch ? "true" : "false");
    mqtt.publish(TOPIC_SENSOR_FLAME, msg, true);
#endif
#if ENABLE_GAS_SENSOR
    snprintf(msg, sizeof(msg), "{\"id\":\"%s\",\"gas\":%d}", SENSOR_UID, gas);
    mqtt.publish(TOPIC_SENSOR_GAS, msg, true);
#endif
  }
#endif
}

// -----------------------------------------------------------------------------
// Boot hardware self-test: proves the buzzer + RGB pins/wiring work, with NO
// dependency on WiFi/MQTT. Runs the instant the board powers on.
void selfTest() {
  Serial.println("[TEST] self-test: buzzer x3 + RGB cycle");
  for (int i = 0; i < 3; i++) {        // 3 audible beeps
    digitalWrite(PIN_BUZZER, HIGH); delay(200);
    digitalWrite(PIN_BUZZER, LOW);  delay(200);
  }
  setRGB(1, 0, 0); delay(500);         // red
  setRGB(0, 1, 0); delay(500);         // green
  setRGB(0, 0, 1); delay(500);         // blue
  setRGB(0, 0, 0);
  Serial.println("[TEST] self-test done");
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED_R, OUTPUT);
  pinMode(PIN_LED_G, OUTPUT);
  pinMode(PIN_LED_B, OUTPUT);
#if ENABLE_FLAME_SENSOR
  pinMode(PIN_FLAME, INPUT);
#endif
  allOff();
  selfTest();                          // <-- immediate buzzer + LED proof on boot
  setRGB(0, 0, 1);                     // blue during boot
  dht.begin();
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  mqtt.setKeepAlive(30);
  // The backend's real alert payload (full event w/ bbox, timestamp, snapshot id)
  // exceeds PubSubClient's default 256-byte buffer, which would silently DROP the
  // message and never fire the callback. Enlarge so real detections get through.
  mqtt.setBufferSize(1024);
  Serial.println("\n[BOOT] PyroEye ESP32-C3 alert node V2");
}

void loop() {
  ensureWifi();
  ensureMqtt();
  if (mqtt.connected()) mqtt.loop();
  servicePattern();
  readDht();
  readSensors();   // flame/gas (compiled out unless enabled in config.h)

  unsigned long now = millis();
  if (now - lastHeartbeat >= HEARTBEAT_MS) {
    lastHeartbeat = now;
    if (mqtt.connected())
      mqtt.publish(TOPIC_STATUS, "{\"component\":\"esp32\",\"online\":true}", true);
    Serial.printf("[HB] wifi=%s mqtt=%s pattern=%d muted=%d temp=%.1f\n",
                  WiFi.status()==WL_CONNECTED?"up":"down",
                  mqtt.connected()?"up":"down", active, muted, temperature);
  }
}
