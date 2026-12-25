import asyncio
import time
from pathlib import Path

from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from brain import brain, describe, remember
from models import ActionMessage, ClientMessage, SpeechMessage, TelemetryMessage

STATIC_DIR = Path(__file__).parent / "static"
MOVE_PAUSE = 1.0    # seconds between chained moves, so each servo reaches its position
FRESH_FRAME_TIMEOUT = 5.0    # seconds to wait for a photo taken after the moves

app = FastAPI()


class ConnectionManager:
    def __init__(self):
        self.clients: list[WebSocket] = []
        self.devices: list[WebSocket] = []
        self.last_telemetry: TelemetryMessage | None = None
        self.last_frame: bytes | None = None    # latest JPEG from the device camera
        self.last_frame_at = 0.0    # time.monotonic() when last_frame arrived

    async def connect(self, websocket: WebSocket, target_list: list[WebSocket]):
        await websocket.accept()
        target_list.append(websocket)

    def disconnect(self, websocket: WebSocket, target_list: list[WebSocket]):
        if websocket in target_list:    # guard: removing a missing item raises ValueError
            target_list.remove(websocket)

    async def send_to_devices(self, action: ActionMessage):
        payload = action.model_dump_json()
        for device in list(self.devices):    # copy: disconnect() mutates the list
            try:
                await device.send_text(payload)
            except Exception as e:
                print(f"device send failed, dropping it: {type(e).__name__}")
                self.disconnect(device, self.devices)


manager = ConnectionManager()


async def wait_for_fresh_frame() -> bytes | None:
    await asyncio.sleep(MOVE_PAUSE)    # let the last move finish before a photo counts
    settled = time.monotonic()
    while time.monotonic() - settled < FRESH_FRAME_TIMEOUT:
        if manager.last_frame is not None and manager.last_frame_at > settled:
            return manager.last_frame
        await asyncio.sleep(0.1)
    return None


@app.get("/health")
def health():
    return {"status": "dume-brain alive"}


@app.get("/frame")
def latest_frame():
    if manager.last_frame is None:
        return Response("no frame yet", status_code=404)
    return Response(
        content=manager.last_frame,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},    # a reload must fetch the new frame
    )


@app.websocket("/ws/client")
async def client_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.clients)
    history = []    # this tab's conversation, text only; brain.remember() fills it
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = ClientMessage.model_validate_json(raw)
            except ValidationError:
                await websocket.send_text(
                    SpeechMessage(text="no te entendí").model_dump_json()
                )
                continue
            current = manager.last_telemetry
            speech, actions, look = await brain(message, current, manager.last_frame, history)
            await websocket.send_text(speech.model_dump_json())
            reply = speech.text
            for i, action in enumerate(actions):
                if i > 0:
                    await asyncio.sleep(MOVE_PAUSE)
                await manager.send_to_devices(action)
            if look:
                frame = await wait_for_fresh_frame()
                # telemetry lags up to 2 s behind a move; the last command is where we are
                position = actions[-1] if actions else manager.last_telemetry
                description = await describe(message, position, frame, history)
                await websocket.send_text(description.model_dump_json())
                reply = f"{reply} {description.text}"
            remember(history, message, current, reply)
    except WebSocketDisconnect:
        manager.disconnect(websocket, manager.clients)
        print(f"client disconnected, {len(manager.clients)} remaining")


@app.websocket("/ws/device")
async def device_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.devices)
    manager.last_telemetry = None    # a new connection may be a rebooted board, re-centered
    manager.last_frame = None
    try:
        while True:
            message = await websocket.receive()    # text (telemetry) or bytes (camera frame)
            if message["type"] == "websocket.disconnect":
                raise WebSocketDisconnect(message.get("code", 1000))
            if message.get("bytes") is not None:
                manager.last_frame = message["bytes"]
                manager.last_frame_at = time.monotonic()
                print(f"frame: {len(manager.last_frame)} bytes")
                continue
            raw = message.get("text") or ""
            try:
                telemetry = TelemetryMessage.model_validate_json(raw)
            except ValidationError as e:
                print(f"invalid telemetry: {e}")
                continue
            print(f"telemetry: pan={telemetry.pan}, tilt={telemetry.tilt}")
            manager.last_telemetry = telemetry
    except WebSocketDisconnect:
        manager.disconnect(websocket, manager.devices)
        if not manager.devices:    # a stale socket closing late must not wipe the live device's state
            manager.last_telemetry = None
            manager.last_frame = None
        print(f"device disconnected, {len(manager.devices)} remaining")


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")