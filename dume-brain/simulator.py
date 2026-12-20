import asyncio
from websockets.asyncio.client import connect

from models import ActionMessage, TelemetryMessage


async def simulator():
    async with connect("ws://127.0.0.1:8000/ws/device") as ws:
        print("simulator connected to /ws/device")
        async for raw in ws:
            action = ActionMessage.model_validate_json(raw)
            print(f"moving to pan={action.pan}, tilt={action.tilt}")
            telemetry = TelemetryMessage(pan=action.pan, tilt=action.tilt)
            await ws.send(telemetry.model_dump_json())


if __name__ == "__main__":
    asyncio.run(simulator())
