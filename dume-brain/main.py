import asyncio
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from brain import brain
from models import ActionMessage, ClientMessage, SpeechMessage, TelemetryMessage

STATIC_DIR = Path(__file__).parent / "static"
MOVE_PAUSE = 1.0    # seconds between chained moves, so each servo reaches its position

app = FastAPI()


class ConnectionManager:
    def __init__(self):
        self.clients: list[WebSocket] = []
        self.devices: list[WebSocket] = []
        self.last_telemetry: TelemetryMessage | None = None
        self.last_frame: bytes | None = None    # latest JPEG from the device camera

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


@app.get("/health")
def health():
    return {"status": "dume-brain alive"}


@app.websocket("/ws/client")
async def client_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.clients)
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
            speech, actions = await brain(message, manager.last_telemetry)
            await websocket.send_text(speech.model_dump_json())
            for i, action in enumerate(actions):
                if i > 0:
                    await asyncio.sleep(MOVE_PAUSE)
                await manager.send_to_devices(action)
    except WebSocketDisconnect:
        manager.disconnect(websocket, manager.clients)
        print(f"client disconnected, {len(manager.clients)} remaining")


@app.websocket("/ws/device")
async def device_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.devices)
    try:
        while True:
            message = await websocket.receive()    # text (telemetry) or bytes (camera frame)
            if message["type"] == "websocket.disconnect":
                raise WebSocketDisconnect(message.get("code", 1000))
            if message.get("bytes") is not None:
                manager.last_frame = message["bytes"]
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
        manager.last_telemetry = None    # a reconnecting device may not be where we last saw it
        manager.last_frame = None
        print(f"device disconnected, {len(manager.devices)} remaining")


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")