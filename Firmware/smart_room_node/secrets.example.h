// Copy to secrets.h and fill in.
#define WIFI_SSID     "your-wifi"
#define WIFI_PASSWORD "your-password"
#define ROOM_ID       "lab1"
#define NODE_ID       "node1"        // unique per ESP32 in a room
#define HAS_RELAYS    true           // false for sensor-only extra nodes

#define USE_MQTT      1              // 0 = HTTP
// MQTT (the laptop running Mosquitto)
#define MQTT_HOST     "192.168.1.10"
#define MQTT_PORT     1883
#define MQTT_USER     "smartroom"
#define MQTT_PASSWORD "change-me"
// HTTP
#define API_URL       "http://192.168.1.10:8000"  // not 127.0.0.1
#define API_KEY       ""             // same as API_KEY in Backend/.env
