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

**Chained moves are paced by the server.** "Look right, then up" makes the
model emit one `move` per step, each computed from where the previous step
leaves the turret. The brain keeps them in order and the server sends them
one at a time, one second apart, so each servo reaches its position before
the next command arrives. The device still receives a single absolute angle
per message — the contract did not change.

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
relative moves built on the last position, or "look right, then up" to see
two moves run one after the other.

### With the real board

The firmware lives in `firmware/dume_firmware/`. Build and flash it with
Arduino IDE 2 from Windows (board **ESP32S3 Dev Module**, core *esp32 by
Espressif Systems* 3.3.x). Arduino IDE cannot open sketches from
`\\wsl.localhost\`, so work on a copy under your Windows `Documents\Arduino`.
In the board options, enable PSRAM and set Flash Size to match the N8R8 module
(8 MB flash, 8 MB PSRAM); the camera does not start without PSRAM. Pick a
Partition Scheme with OTA support, such as *8M with spiffs (3MB APP/1.5MB
SPIFFS)* — anything marked "No OTA" breaks wireless updates.

**Flashing.** The firmware supports over-the-air (OTA) updates: once a board
runs it, it shows up in Arduino IDE under Tools → Port → Network ports as
`dume at <board-ip>`, and uploads go over Wi-Fi after asking for `OTA_PASS`.
USB is only needed for the very first flash, or to recover a board whose
firmware crashes before OTA starts. For a USB flash, follow
[the USB procedure](#flashing-over-usb).

Libraries: ArduinoWebsockets, ArduinoJson, ESP32Servo (WiFi ships with the core).

1. Create `firmware/dume_firmware/secrets.h` (gitignored) with your Wi-Fi
   credentials:
   ```cpp
   #define WIFI_SSID "your_network"
   #define WIFI_PASS "your_password"
   #define OTA_PASS  "choose_an_ota_password"
   ```
   Keep `OTA_PASS` to plain ASCII letters, digits, `-` and `_`: quotes,
   backslashes or accented characters can make the password the board stores
   differ from the one you type, and OTA authentication fails.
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

Freenove ESP32-S3-WROOM (N8R8) with camera · MG90S pan servo + SG90 tilt servo ·
Jesverty SPS-3010S bench PSU · 1000 µF 25 V capacitor · parts printed on a
Bambu Lab A1.

### Mechanics

- **Base** — holds the MG90S pan servo.
- **Tilt yoke v2** — sits on the pan servo's horn; a 30 mm arm with a
  channel for the tilt servo's cable carries the SG90 tilt servo.
- **Cradle** — carries the Freenove board with its camera. The tilt horn is
  tied to the cradle with two cable ties plus the center screw.

The printed parts are modelled in CadQuery; sources, STL and STEP files are in
[`cad/`](cad/).

### Wiring (breadboard)

| Rail | What connects there |
|---|---|
| Column 56 — +5 V servos | Jesverty (+), red wires of both servos, capacitor (+) leg, board's 5V pin |
| Column 59 — common GND | Jesverty (−), brown wires of both servos, capacitor (−) leg, board's GND |

| Signal | Pin |
|---|---|
| pan | GPIO 14 |
| tilt | GPIO 21 |

### Power

The Jesverty SPS-3010S bench supply runs at **5.00 V with a 1.50 A current
limit**. The board is powered through its 5V pin from the same line as the
servos.

> **Warning:** do not plug USB into the board while the Jesverty is feeding
> its 5V pin — that puts two supplies in parallel. Never put more than 5 V on
> the 5V pin.

Switching the Jesverty off is not enough on its own: with USB plugged in, the
board's 5V pin carries USB power *out* onto the servo rail, so the servos are
powered from the PC's USB port (and center themselves at boot). That can
exceed what a USB port supplies, and it back-feeds the Jesverty's terminals.

#### Flashing over USB

1. Unplug USB.
2. Pull the jumper between the board's 5V pin and the +5 V rail (column 56).
   Leave the common GND and both signal wires in place.
3. Make sure the Jesverty is off.
4. Plug USB in and flash. The servos stay unpowered, so the cradle can be
   turned by hand to clear the USB-C connector.
5. Afterwards, in this order: unplug USB → put the 5V jumper back → switch the
   Jesverty on.

### Known limitations

- With the tilt at 90°, the USB-C connector does not fit: it hits the yoke's
  plate. Since OTA, this only matters for a USB flash (see above).
- The server's address is hardcoded in the firmware and breaks when DHCP
  hands the PC a new IP.