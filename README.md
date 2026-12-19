# DUM-E

A desk assistant that listens, thinks and moves — built in stages, from a
pan-tilt camera turret into a voice-driven articulated arm.

**Status:** Phase 1 of 4 — backend skeleton working. Hardware not connected yet.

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

## Stack

Python · FastAPI · WebSockets · Pydantic · Docker

## Running it

```bash
cd dume-brain
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
fastapi dev main.py
```

Open `http://127.0.0.1:8000` and connect from the browser console:

```javascript
// device
const dev = new WebSocket("ws://127.0.0.1:8000/ws/device");
dev.onmessage = (e) => console.log("device received:", e.data);

// client
const cli = new WebSocket("ws://127.0.0.1:8000/ws/client");
cli.onopen = () => cli.send("look left");
```

The message typed into the client arrives at the device.

## Roadmap

- [x] **Phase 1** — FastAPI skeleton, WebSocket endpoints, connection manager
- [ ] **Phase 2** — LLM with tool calling, strict Pydantic validation
- [ ] **Phase 3** — real-time voice (STT in, TTS out)
- [ ] **Phase 4** — containerised deployment

### Hardware

ESP32-S3 camera board · 2× MG90S metal-gear servos · bench PSU · printed chassis (Bambu Lab A1)