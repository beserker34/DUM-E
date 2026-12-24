#include <WiFi.h>
#include <ArduinoOTA.h>
#include <ArduinoWebsockets.h>
#include <ArduinoJson.h>
#include "secrets.h"
#include <ESP32Servo.h>

using namespace websockets;

const char* WS_URL    = "ws://10.0.0.145:8000/ws/device";

WebsocketsClient client;

Servo panServo;
Servo tiltServo;
const int PAN_PIN  = 14;
const int TILT_PIN = 21;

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

    currentPan  = constrain((int)doc["pan"],  0, 180);
    currentTilt = constrain((int)doc["tilt"], 0, 180);

    Serial.printf("action: pan=%d tilt=%d\n", currentPan, currentTilt);
    panServo.write(currentPan);
    tiltServo.write(currentTilt);
}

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

void setupOTA() {
    ArduinoOTA.setHostname("dume");
    ArduinoOTA.setPassword(OTA_PASS);

    ArduinoOTA.onStart([]() { Serial.println("ota: start"); });
    ArduinoOTA.onEnd([]() { Serial.println("ota: done, rebooting"); });
    ArduinoOTA.onError([](ota_error_t error) { Serial.printf("ota: error %u\n", error); });

    ArduinoOTA.begin();
    Serial.println("ota ready");
}

void setup() {
    Serial.begin(115200);
    delay(1000);

    panServo.attach(PAN_PIN);
    panServo.write(currentPan);

    tiltServo.attach(TILT_PIN);
    tiltServo.write(currentTilt);

    connectWiFi();
    setupOTA();    // right after Wi-Fi: OTA must survive a server that is down

    client.onMessage(onMessage);
    client.onEvent(onEvent);

    Serial.printf("connecting to %s\n", WS_URL);
    client.connect(WS_URL);
}

void loop() {
    ArduinoOTA.handle();    // before the reconnect branch, so OTA works without the server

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
