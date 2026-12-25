# DUM-E

A desk assistant that listens, thinks and moves — built in stages, from a
pan-tilt camera turret into a voice-driven articulated arm.

**Status:** Phase 4 of 5 in progress. The pan-tilt turret is assembled and
both axes move on spoken commands, 2–3 s end to end. The board's camera
streams a JPEG to the brain every 2 s, and DUM-E answers what it sees: "what
do you see?" describes the current view without moving, and "look up and
tell me what you see" moves first, then describes the new view. It remembers
the last 15 exchanges of a conversation, so "do it again" or "go back to
where you were" work.

## Architecture

```
  Browser / voice          FastAPI backend           ESP32-S3 turret
   ┌───────────┐            ┌───────────┐            ┌───────────┐
   │  client   │◄──ws──────►│   brain   │◄──ws──────►│  device   │
   └───────────┘            └───────────┘            └───────────┘
      speech                  routing +                 actions
                              decisions                 telemetry
                                                        camera frames
```

Three pieces that fail, change and deploy independently.

One command, end to end:

```
voice in the browser → Web Speech API → /ws/client → Gemini calls move(pan, tilt)
→ /ws/device → PWM on GPIO 14 (pan) and 21 (tilt) → servos turn → telemetry back to the brain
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
becomes an absolute angle computed from the current one. When a device
connects (it may have just rebooted and re-centered) or the last one
disconnects, the position is forgotten rather than trusted stale. A stale
socket that closes late never wipes the live device's state.

**Chained moves are paced by the server.** "Look right, then up" makes the
model emit one `move` per step, each computed from where the previous step
leaves the turret. The brain keeps them in order and the server sends them
one at a time, one second apart, so each servo reaches its position before
the next command arrives. The device still receives a single absolute angle
per message — the contract did not change.

**Camera frames ride the device socket, like telemetry.** Every 2 s the board
sends a JPEG as a *binary* WebSocket message on `/ws/device`; text messages on
the same socket are still telemetry. The server keeps only the latest frame,
next to the latest telemetry, and forgets both under the same rules.
No new socket, no new registry. If frames ever need to arrive many times a
second (face tracking), that is the point to measure whether they delay move
commands and deserve their own channel. `GET /frame` serves the latest frame
over plain HTTP, to see exactly what the brain sees.

**Every command carries the latest photo; seeing after a move takes a second
turn.** The brain attaches the latest frame to every Gemini call, so there is
one call per command and the model decides when the image matters. Asked to
describe without moving, it answers with text and calls no tool — the turret
stays still because nothing is sent. Asked to move *and* describe, the photo
it has is from before the move, so it calls `move` and then `look`. The
server runs the moves, waits for a frame that arrived after the turret
settled, and makes a second call with that frame and **no tools**. The reason
for the second turn: with tool calling, a model that calls a tool tends to
hold its words until it gets the tool's result back, and in a single call
that result never comes — the description simply went missing. With no tools
on offer, the second call can only answer in text.

**Memory is the conversation, resent every call.** The model remembers
nothing by itself, so each browser connection keeps its last 15 exchanges
and sends them before the new command. Old turns are text only — only the
current turn carries a photo, since photos are the expensive part; what DUM-E
saw earlier it knows from what it said. Moves are recorded as the position
on the user's side of each turn ("Current position: pan=0, tilt=90. User:
…"), the same shape as the live command, and never as notes inside DUM-E's
replies: the model copies the style of its own earlier replies, and the
browser would read those notes aloud.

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
two moves run one after the other. Then "go back to where you were" or "what
did I ask you?" to see the conversation memory. The simulator sends no
camera frames, so asked what it sees, DUM-E says it cannot see.

### With the real board

The firmware lives in `firmware/dume_firmware/`. Build and flash it with
Arduino IDE 2 from Windows (board **ESP32S3 Dev Module**, core *esp32 by
Espressif Systems* 3.3.x). Arduino IDE cannot open sketches from
`\\wsl.localhost\`, so work on a copy under your Windows `Documents\Arduino`.
Board options for the N8R8 module (8 MB **quad** flash, 8 MB **octal** PSRAM):

| Option | Value |
|---|---|
| Flash Mode | **QIO 80MHz** — not "OPI", which is for octal-flash modules |
| Flash Size | 8MB (64Mb) |
| PSRAM | **OPI PSRAM** — the camera does not start without PSRAM |
| Partition Scheme | *8M with spiffs (3MB APP/1.5MB SPIFFS)* — anything marked "No OTA" breaks wireless updates |

The camera pins are Espressif's `CAMERA_MODEL_ESP32S3_EYE` profile, the one
Freenove's own camera examples use for this board.

**Flashing.** The firmware supports over-the-air (OTA) updates: once a board
runs it, it shows up in Arduino IDE under Tools → Port → Network ports as
`dume at <board-ip>`, and uploads go over Wi-Fi after asking for `OTA_PASS`.
USB is only needed for the very first flash, or to recover a board whose
firmware crashes before OTA starts. For a USB flash, follow
[the USB procedure](#flashing-over-usb).

OTA quirks seen so far:
- After each OTA reboot, re-select `dume at <board-ip>` in Tools → Port before
  the next upload. A stale selection shows up as Port `"<ip>"` without the
  name, and the upload fails with
  `invalid int value: '{upload.port.properties.port}'`.
- `Unexpected response from device: '896'` after a successful upload is
  harmless: the board reports how many bytes it has after a pause in the
  transfer.
- The firmware turns Wi-Fi modem sleep off and gives OTA 5 s per chunk
  (default 1 s). With the defaults, short Wi-Fi stalls aborted uploads at a
  few percent with `WinError 10053`.
- The serial monitor does not work over a network port. Camera errors are sent
  to the server as text instead and show up in its log as "invalid telemetry".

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
link drops, and sends telemetry and a camera frame every 2 s — the server log
shows `frame: <n> bytes`. Run it instead of `simulator.py`. Open
`http://127.0.0.1:8000/frame` to see the latest frame (reload for a new one),
then ask "what do you see?" or "look at the ceiling and tell me what you see".

## Roadmap

- [x] **Phase 1** — FastAPI skeleton, WebSocket endpoints, Pydantic contract, fake brain, Python ESP32 simulator
- [x] **Phase 2** — real LLM with tool calling, bilingual voice client, DUM-E personality, telemetry-aware relative moves
- [x] **Phase 3** — ESP32-S3 firmware, pan servo driven by voice end to end
- [ ] **Phase 4** — complete turret: bench power, tilt servo, printed pan-tilt chassis, camera
- [ ] **Phase 5** — articulated arm

## Hardware

Freenove ESP32-S3-WROOM (N8R8) with a GC0308 camera · MG90S pan servo + SG90 tilt servo ·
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
- The board's GC0308 sensor (Freenove documents an OV2640 or OV3660) has no
  hardware JPEG. The firmware falls back to raw RGB565 at 640×480 and
  compresses each frame in software with `frame2jpg()` (~14–15 KB per frame).
  While it compresses, `loop()` handles nothing else. A sensor with hardware
  JPEG would be used as-is, with no code change.
- The camera image is mirrored. Descriptions do not care; face tracking will
  have to flip the direction it turns.
- DUM-E looks once, after all the moves of a command: "look right and
  describe, then left and describe" only describes the left.
- Every command sends a photo to Gemini, so plain moves pay for image tokens
  too.
- `GET /frame` has no authentication: anyone on the LAN can see the camera.
  The WebSocket endpoints are just as open.
- Memory lives as long as the browser's connection. Reloading the page, or
  `fastapi dev` restarting the server after a code change, starts the
  conversation from zero.
- Every call resends the remembered exchanges, so a long conversation costs
  more tokens per command than a fresh one (bounded at 15 exchanges).