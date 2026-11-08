import asyncio
import base64
import json
import websockets
from pathlib import Path

async def test_frame():
    uri = 'ws://127.0.0.1:8000/api/ws/detections'
    img_candidates = list(Path('.').glob('**/*.jpg'))
    if not img_candidates:
        print("No test jpg found")
        return
    img_path = img_candidates[0]
    print(f"Testing with image: {img_path}")
    with open(img_path, 'rb') as f:
        img_b64 = base64.b64encode(f.read()).decode('utf-8')
    async with websockets.connect(uri) as ws:
        await ws.recv() # initial greeting
        await ws.send(json.dumps({
            'type': 'frame',
            'frame': 'data:image/jpeg;base64,' + img_b64,
            'sessionId': 'sess_live',
            'detectPose': True
        }))
        res = await ws.recv()
        d = json.loads(res)
        print("Response status:", d.get("status"))
        print("Total persons:", d.get("totalPersons"))
        print("FPS:", d.get("processingFps"))
        print("Latency (ms):", d.get("processingTimeMs"))
        for b in d.get("detections", []):
            print(f"Track: {b.get('id')} | Name: {b.get('studentName')} | Roll: {b.get('rollNo')} | Status: {b.get('verificationStatus')} | Color: {b.get('statusColor')}")

if __name__ == '__main__':
    asyncio.run(test_frame())

