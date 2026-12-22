# DUM-E

A desk assistant that listens, thinks and moves — built in stages, from a
pan-tilt camera turret into a voice-driven articulated arm.

**Status:** Phase 3 of 5 complete. The full chain runs on real hardware: a
spoken command in the browser turns the pan servo on an ESP32-S3, and the
board reports its position back — 2–3 s end to end.

## Architecture

```
  Browser / voice          FastAPI backend           ESP32-S3 turret
   ┌───────────┐            ┌───────────┐            ┌───────────┐
   │  client   │◄──ws──────►│   brain   │◄──ws──────►│  device   │
   └───────────┘            └───────────┘            └───────────┘
      speech                  routing +                 actions
                              decisions                 telemetry
```

Three pieces that fail, change and deploy independently.

One command, end to end:

```
voice in the browser → Web Speech API → /ws/client → Gemini calls move(pan, tilt)
→ /ws/device → PWM on GPIO 14 → servo turns → telemetry back to the brain
```

The brain never talks to "an ESP32" — it talks to "a device". That indirection is
what lets a Python simulator stand in for the board while the hardware is still in
a box, and what makes swapping the board later a non-event.

### Design decisions

**Absolute angles, not deltas.** The device is told `pan: 45`, never `pan: +15`.
A lost message with deltas desynchronises the server and the turret permanently;
with absolute angles the next message corrects it.

**Bounds live in the schema.** Servo limits are enforced server-side before a
command leaves the brain, so a hallucinated `pan: 999` from the language model
never reaches the hardware.

**Two connection registries, not one.** Clients and devices are tracked
separately so an action can be routed to the turret without broadcasting it to
every open browser tab.

**Telemetry closes the loop.** The device reports where it actually is, and the
brain keeps the last report and hands it to the language model with every
command. That is what makes relative commands work — "a bit more to the left"
becomes an absolute angle computed from the current one. When the device
disconnects, the position is forgotten rather than trusted stale.

## Stack

Python · FastAPI · WebSockets · Pydantic · Gemini · ESP32-S3 (Arduino C++)

## Running it

Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
and put it in `dume-brain/.env`:

```
GEMINI_API_KEY=your_key_here
```

Then start the server:

```bash
cd dume-brain
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
fastapi dev main.py
```

In a second terminal, run the fake ESP32:

```bash
cd dume-brain
source .venv/bin/activate
python simulator.py
```

Then open `http://127.0.0.1:8000` in a Chromium-based browser. The page has
a push-to-talk mic button (hold while speaking), a text input as fallback,
and a Spanish/English toggle. DUM-E replies in voice, the simulator prints
the action it received, and sends telemetry back to the server. Try a
sequence like "look left" → "a bit to the right" → "a bit higher" to see
relative moves built on the last position.

### With the real board

The firmware lives in `firmware/dume_firmware/`. Build and flash it with
Arduino IDE 2 from Windows (board **ESP32S3 Dev Module**, core *esp32 by
Espressif Systems* 3.3.x). Arduino IDE cannot open sketches from
`\\wsl.localhost\`, so work on a copy under your Windows `Documents\Arduino`.

Libraries: ArduinoWebsockets, ArduinoJson, ESP32Servo (WiFi ships with the core).

1. Create `firmware/dume_firmware/secrets.h` (gitignored) with your Wi-Fi
   credentials:
   ```cpp
   #define WIFI_SSID "your_network"
   #define WIFI_PASS "your_password"
   ```
2. Set `WS_URL` in the sketch to your PC's LAN IP: `ws://<ip>:8000/ws/device`.
3. Make the server reachable from the LAN. On WSL2 that means
   `networkingMode=mirrored` in `%UserProfile%\.wslconfig`, and starting the
   server with `fastapi dev main.py --host 0.0.0.0`.

The board connects to Wi-Fi, then to the brain, reconnects on its own if the
link drops, and sends telemetry every 2 s. Run it instead of `simulator.py`.

## Roadmap

- [x] **Phase 1** — FastAPI skeleton, WebSocket endpoints, Pydantic contract, fake brain, Python ESP32 simulator
- [x] **Phase 2** — real LLM with tool calling, bilingual voice client, DUM-E personality, telemetry-aware relative moves
- [x] **Phase 3** — ESP32-S3 firmware, pan servo driven by voice end to end
- [ ] **Phase 4** — complete turret: bench power, tilt servo, printed pan-tilt chassis, camera
- [ ] **Phase 5** — articulated arm

## Hardware

Freenove ESP32-S3-WROOM (N8R8) on its GPIO extension board · MG90S metal-gear
servos · Jesverty SPS-3010S bench PSU · chassis printed on a Bambu Lab A1.

Current wiring (pan axis only):

| Servo wire | Goes to |
|---|---|
| signal (orange) | GPIO 14 |
| V+ (red) | 5V pin on the extension board (straight from USB) |
| GND (brown) | GND on the extension board |

Running a servo from USB power is only safe for **one servo with no load**.
An MG90S draws about 10 mA idle, 120–250 mA moving and 700–1500 mA stalled.
Before the servo carries any weight, it moves to the bench supply (5 V,
current limit 1 A) with a 1000 µF capacitor across the rails, and the supply's
ground is tied to the board's ground.

### Known limitations

- The server's address is hardcoded in the firmware and breaks when DHCP
  hands the PC a new IP.
- The message contract and telemetry already carry `tilt`, but there is no
  tilt servo yet, so the reported tilt never changes.
- The camera needs PSRAM enabled and the flash size set to match the N8R8
  module in Arduino IDE; neither is configured yet.