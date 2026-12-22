#include <WiFi.h>
#include <ArduinoWebsockets.h>
#include <ArduinoJson.h>
#include "secrets.h"
#include <ESP32Servo.h>

using namespace websockets;

const char* WS_URL    = "ws://10.0.0.145:8000/ws/device";

WebsocketsClient client;

Servo panServo;
const int PAN_PIN = 14;

int currentPan  = 90;
int currentTilt = 90;

unsigned long lastTelemetry = 0;
const unsigned long TELEMETRY_INTERVAL = 2000;

void onMessage(WebsocketsMessage message) {
    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, message.data());

    if (err) {
        Serial.print("bad json: ");
        Serial.println(err.c_str());
        return;
    }

    if (!doc["pan"].is<int>() || !doc["tilt"].is<int>()) {
        Serial.println("message missing pan/tilt");
        return;
    }

    currentPan  = doc["pan"];
    currentTilt = doc["tilt"];

    Serial.printf("action: pan=%d tilt=%d\n", currentPan, currentTilt);
    panServo.write(currentPan);}

void onEvent(WebsocketsEvent event, String data) {
    if (event == WebsocketsEvent::ConnectionOpened) {
        Serial.println("websocket connected");
    } else if (event == WebsocketsEvent::ConnectionClosed) {
        Serial.println("websocket closed");
    }
}

void sendTelemetry() {
    JsonDocument doc;
    doc["pan"]  = currentPan;
    doc["tilt"] = currentTilt;

    String payload;
    serializeJson(doc, payload);
    client.send(payload);
}

void connectWiFi() {
    Serial.printf("connecting to %s", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASS);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    Serial.println();
    Serial.print("wifi ok, ip: ");
    Serial.println(WiFi.localIP());
}

void setup() {
    Serial.begin(115200);
    delay(1000);

    panServo.attach(PAN_PIN);
    panServo.write(currentPan);

    connectWiFi();

    client.onMessage(onMessage);
    client.onEvent(onEvent);

    Serial.printf("connecting to %s\n", WS_URL);
    client.connect(WS_URL);
}

void loop() {
    if (!client.available()) {
        Serial.println("reconnecting...");
        delay(2000);
        client.connect(WS_URL);
        return;
    }

    client.poll();

    if (millis() - lastTelemetry >= TELEMETRY_INTERVAL) {
        sendTelemetry();
        lastTelemetry = millis();
    }
}
