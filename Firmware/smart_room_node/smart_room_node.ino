// ESP32 room node: sends SCD41 + PIR readings, drives relays. MQTT or HTTP.
// Libraries: "SparkFun SCD4x Arduino Library", "ArduinoJson" (v7), "PubSubClient".
#include <WiFi.h>
#include <HTTPClient.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <ArduinoJson.h>
#include "SparkFun_SCD4x_Arduino_Library.h"
#include "secrets.h"

const int PIR_PIN = 27, LIGHT_PIN = 25, FAN_PIN = 26, AC_PIN = 33;
const bool RELAY_ACTIVE_LOW = true;  // most relay boards

SCD4x scd;
WiFiClient net;
PubSubClient mqtt(net);
bool motionSeen = false;
unsigned long lastSend = 0, lastConnect = 0;

void relay(int pin, bool on) { digitalWrite(pin, (on != RELAY_ACTIVE_LOW) ? HIGH : LOW); }

void setRelays(JsonObject state) {
  if (state["light"].is<bool>()) relay(LIGHT_PIN, state["light"]);
  if (state["fan"].is<bool>()) relay(FAN_PIN, state["fan"]);
  if (state["ac"].is<bool>()) relay(AC_PIN, state["ac"]);
}

void onMessage(char* topic, byte* payload, unsigned int length) {
  JsonDocument doc;
  if (HAS_RELAYS && !deserializeJson(doc, payload, length)) setRelays(doc.as<JsonObject>());
}

void setup() {
  Serial.begin(115200);
  pinMode(PIR_PIN, INPUT);
  if (HAS_RELAYS)
    for (int pin : {LIGHT_PIN, FAN_PIN, AC_PIN}) { relay(pin, false); pinMode(pin, OUTPUT); relay(pin, false); }
  Wire.begin();  // SDA 21, SCL 22
  if (!scd.begin()) Serial.println("SCD41 not found, check wiring");
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  mqtt.setBufferSize(512);
}

void connectMqtt() {
  if (mqtt.connected() || millis() - lastConnect < 5000) return;
  lastConnect = millis();
  String id = String(ROOM_ID) + "-" + NODE_ID;
  if (mqtt.connect(id.c_str(), MQTT_USER, MQTT_PASSWORD))
    mqtt.subscribe(("smartroom/" + String(ROOM_ID) + "/devices").c_str(), 1);
  else
    Serial.printf("MQTT failed, state %d\n", mqtt.state());
}

void applyDevicesHttp() {
  HTTPClient http;
  http.begin(String(API_URL) + "/api/devices?room=" + ROOM_ID);
  http.addHeader("X-API-Key", API_KEY);
  if (http.GET() == 200) {
    JsonDocument doc, state;
    if (!deserializeJson(doc, http.getString())) {
      for (JsonObject d : doc.as<JsonArray>()) state[d["device_type"].as<String>()] = d["is_on"].as<bool>();
      setRelays(state.as<JsonObject>());
    }
  }
  http.end();
}

void sendReading() {
  if (!scd.readMeasurement()) return;  // new data about every 5 s
  JsonDocument doc;
  doc["room_id"] = ROOM_ID;
  doc["node_id"] = NODE_ID;
  doc["temperature_c"] = scd.getTemperature();
  doc["humidity_pct"] = scd.getHumidity();
  doc["co2_ppm"] = scd.getCO2();
  doc["motion_detected"] = motionSeen;
  // co_ppm is not sent: calibrate the MQ-7 (with its heater cycle) first.
  String body;
  serializeJson(doc, body);
#if USE_MQTT
  String topic = "smartroom/" + String(ROOM_ID) + "/readings";
  if (mqtt.publish(topic.c_str(), body.c_str())) motionSeen = false;
#else
  HTTPClient http;
  http.begin(String(API_URL) + "/api/readings");
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-API-Key", API_KEY);
  if (http.POST(body) == 201) motionSeen = false;
  http.end();
#endif
  Serial.println(body);
}

void loop() {
  if (digitalRead(PIR_PIN)) motionSeen = true;
  if (WiFi.status() == WL_CONNECTED) {
#if USE_MQTT
    connectMqtt();
    mqtt.loop();
#endif
    if (millis() - lastSend >= 5000) {
      lastSend = millis();
      sendReading();
#if !USE_MQTT
      if (HAS_RELAYS) applyDevicesHttp();
#endif
    }
  }
  delay(50);
}
