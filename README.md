# DUM-E

A desk assistant that listens, thinks and moves — built in stages, from a
pan-tilt camera turret into a voice-driven articulated arm.

**Status:** Phase 2 of 4 complete, with a bilingual browser client that talks
back in character. Hardware not connected yet.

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

**Telemetry closes the loop.** The device reports where it actually is, and the
brain keeps the last report and hands it to the language model with every
command. That is what makes relative commands work — "a bit more to the left"
becomes an absolute angle computed from the current one. When the device
disconnects, the position is forgotten rather than trusted stale.

## Stack

Python · FastAPI · WebSockets · Pydantic · Gemini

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

## Roadmap

- [x] **Phase 1** — FastAPI skeleton, WebSocket endpoints, Pydantic contract, fake brain, Python ESP32 simulator
- [x] **Phase 2** — real LLM with tool calling, bilingual voice client, DUM-E personality, telemetry-aware relative moves
- [ ] **Phase 3** — firmware and servos
- [ ] **Phase 4** — articulated arm

### Hardware

ESP32-S3 camera board · 2× MG90S metal-gear servos · bench PSU · printed chassis (Bambu Lab A1)