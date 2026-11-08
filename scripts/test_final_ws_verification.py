import asyncio
import base64
import json
import websockets

async def test_live_stream():
    uri = 'ws://127.0.0.1:8000/api/ws/detections'
    with open('bus.jpg', 'rb') as f:
        img_b64 = base64.b64encode(f.read()).decode('utf-8')

    async with websockets.connect(uri) as ws:
        init_raw = await ws.recv()
        await ws.send(json.dumps({
            "type": "frame",
            "frame": "data:image/jpeg;base64," + img_b64,
            "sessionId": "sess_live",
            "detectPose": True
        }))
        res_raw = await ws.recv()
        print("RAW RESPONSE:", res_raw)

if __name__ == "__main__":
    asyncio.run(test_live_stream())
