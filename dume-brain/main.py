from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()


class ConnectionManager:
    def __init__(self):
        self.clients: list[WebSocket] = []
        self.devices: list[WebSocket] = []

    async def connect(self, websocket: WebSocket, target_list: list[WebSocket]):
        await websocket.accept()
        target_list.append(websocket)

    def disconnect(self, websocket: WebSocket, target_list: list[WebSocket]):
        if websocket in target_list:    # guard: removing a missing item raises ValueError
            target_list.remove(websocket)

    async def send_to_devices(self, text: str):
        for device in self.devices:
            await device.send_text(text)


manager = ConnectionManager()


@app.get("/")
def root():
    return {"status": "dume-brain alive"}


@app.websocket("/ws/client")
async def client_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.clients)
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_text(f"received: {text}")
            await manager.send_to_devices(f"action: {text}")
    except WebSocketDisconnect:
        manager.disconnect(websocket, manager.clients)
        print(f"client disconnected, {len(manager.clients)} remaining")


@app.websocket("/ws/device")
async def device_ws(websocket: WebSocket):
    await manager.connect(websocket, manager.devices)
    try:
        while True:
            text = await websocket.receive_text()
            print(f"telemetry: {text}")
    except WebSocketDisconnect:
        manager.disconnect(websocket, manager.devices)
        print(f"device disconnected, {len(manager.devices)} remaining")