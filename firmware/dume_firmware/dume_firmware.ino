#include <WiFi.h>
#include <ArduinoOTA.h>
#include <ArduinoWebsockets.h>
#include <ArduinoJson.h>
#include "secrets.h"
#include <ESP32Servo.h>
#include "esp_camera.h"
#include "img_converters.h"

using namespace websockets;

// Camera pins: CAMERA_MODEL_ESP32S3_EYE in Espressif's camera_pins.h, the
// profile Freenove's own ESP32-S3-WROOM camera examples use.
#define PWDN_GPIO_NUM  -1
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM  15
#define SIOD_GPIO_NUM  4
#define SIOC_GPIO_NUM  5
#define Y2_GPIO_NUM    11
#define Y3_GPIO_NUM    9
#define Y4_GPIO_NUM    8
#define Y5_GPIO_NUM    10
#define Y6_GPIO_NUM    12
#define Y7_GPIO_NUM    18
#define Y8_GPIO_NUM    17
#define Y9_GPIO_NUM    16
#define VSYNC_GPIO_NUM 6
#define HREF_GPIO_NUM  7
#define PCLK_GPIO_NUM  13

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

bool cameraReady = false;
String cameraStatus = "cam not started";    // debug: sent as text while the camera is down
unsigned long lastFrame = 0;
const unsigned long FRAME_INTERVAL = 2000;
const uint8_t SOFT_JPEG_QUALITY = 70;    // frame2jpg: 1-100, HIGHER = better (opposite of jpeg_quality)
int timedFrames = 0;                     // debug: how many encode timings were reported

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

bool setupCamera() {
    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;    // LEDC timer 0 drives XCLK; servos use timers 1-3
    config.ledc_timer   = LEDC_TIMER_0;
    config.pin_d0       = Y2_GPIO_NUM;
    config.pin_d1       = Y3_GPIO_NUM;
    config.pin_d2       = Y4_GPIO_NUM;
    config.pin_d3       = Y5_GPIO_NUM;
    config.pin_d4       = Y6_GPIO_NUM;
    config.pin_d5       = Y7_GPIO_NUM;
    config.pin_d6       = Y8_GPIO_NUM;
    config.pin_d7       = Y9_GPIO_NUM;
    config.pin_xclk     = XCLK_GPIO_NUM;
    config.pin_pclk     = PCLK_GPIO_NUM;
    config.pin_vsync    = VSYNC_GPIO_NUM;
    config.pin_href     = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn     = PWDN_GPIO_NUM;
    config.pin_reset    = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size   = FRAMESIZE_VGA;     // 640x480
    config.jpeg_quality = 12;                // 0-63, lower = better quality and bigger file
    config.fb_count     = 2;
    config.fb_location  = CAMERA_FB_IN_PSRAM;
    config.grab_mode    = CAMERA_GRAB_LATEST;

    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        // Sensors without hardware JPEG (this board's GC0308) refuse PIXFORMAT_JPEG:
        // capture raw RGB565 instead; sendFrame() compresses it in software.
        config.pixel_format = PIXFORMAT_RGB565;
        err = esp_camera_init(&config);
    }
    if (err != ESP_OK) {
        Serial.printf("camera init failed: 0x%x\n", err);
        cameraStatus = "cam init err 0x" + String(err, HEX) + " psram=" + String((int)psramFound());
        return false;
    }
    Serial.println("camera ready");
    return true;
}

void sendFrame() {
    camera_fb_t* fb = esp_camera_fb_get();
    if (!fb) {
        Serial.println("camera capture failed");
        client.send("cam capture fail");    // debug
        return;
    }

    bool sent;
    size_t len;
    if (fb->format == PIXFORMAT_JPEG) {
        len  = fb->len;
        sent = client.sendBinary((const char*)fb->buf, len);
        esp_camera_fb_return(fb);    // hand the buffer back, or the camera runs out of them
    } else {
        uint8_t* jpg = nullptr;
        unsigned long start = millis();
        bool encoded = frame2jpg(fb, SOFT_JPEG_QUALITY, &jpg, &len);
        unsigned long encodeMs = millis() - start;
        esp_camera_fb_return(fb);    // the raw frame is no longer needed
        if (!encoded) {              // frame2jpg already freed its buffer on failure
            client.send("jpg encode fail");    // debug
            return;
        }
        sent = client.sendBinary((const char*)jpg, len);
        free(jpg);                   // on success the JPEG buffer is ours to free
        if (timedFrames < 3) {       // debug: measure the software encoder on real frames
            client.send("jpg " + String(len) + "B in " + String(encodeMs) + "ms");
            timedFrames++;
        }
    }
    if (!sent) {
        client.send("frame send fail " + String(len));    // debug
    }
}

void connectWiFi() {
    Serial.printf("connecting to %s", WIFI_SSID);
    WiFi.begin(WIFI_SSID, WIFI_PASS);

    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }

    WiFi.setSleep(false);    // modem sleep stalls long transfers (OTA, camera frames)

    Serial.println();
    Serial.print("wifi ok, ip: ");
    Serial.println(WiFi.localIP());
}

void setupOTA() {
    ArduinoOTA.setHostname("dume");
    ArduinoOTA.setPassword(OTA_PASS);
    ArduinoOTA.setTimeout(5000);    // default 1 s per chunk; give a shaky Wi-Fi link room

    ArduinoOTA.onStart([]() { Serial.println("ota: start"); });
    ArduinoOTA.onEnd([]() { Serial.println("ota: done, rebooting"); });
    ArduinoOTA.onError([](ota_error_t error) { Serial.printf("ota: error %u\n", error); });

    ArduinoOTA.begin();
    Serial.println("ota ready");
}

void setup() {
    Serial.begin(115200);
    delay(1000);

    // Keep LEDC timer 0 free for the camera's XCLK.
    ESP32PWM::allocateTimer(1);
    ESP32PWM::allocateTimer(2);
    ESP32PWM::allocateTimer(3);

    panServo.attach(PAN_PIN);
    panServo.write(currentPan);

    tiltServo.attach(TILT_PIN);
    tiltServo.write(currentTilt);

    connectWiFi();
    setupOTA();    // right after Wi-Fi: OTA must survive a server that is down
    cameraReady = setupCamera();    // after OTA: a camera that hangs must not lock out OTA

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

    if (millis() - lastFrame >= FRAME_INTERVAL) {
        if (cameraReady) {
            sendFrame();
        } else {
            client.send(cameraStatus);    // debug: shows up as "invalid telemetry" in the server log
        }
        lastFrame = millis();
    }
}
