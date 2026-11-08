import asyncio
import base64
import json
import time
import cv2
import numpy as np
import websockets

async def test_websocket_stream():
    uri = "ws://127.0.0.1:8000/api/ws/detections"
    print(f"Connecting to WebSocket: {uri} ...")

    # Load actual registered frontal photo or create synthetic test frame
    img_path = "data/student_photos/stu_18/frontal.jpg"
    frame = cv2.imread(img_path)
    if frame is None:
        print("Warning: sample image not found, generating synthetic test frame")
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(frame, "Test Classroom", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    else:
        frame = cv2.resize(frame, (640, 480))

    _, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    jpg_as_text = base64.b64encode(buffer).decode("utf-8")
    data_url = f"data:image/jpeg;base64,{jpg_as_text}"

    async with websockets.connect(uri) as websocket:
        print("Connected to WebSocket successfully!")

        latencies = []
        # Send 5 frames to test temporal tracking and recognition
        for i in range(5):
            payload = {
                "type": "frame",
                "image": data_url,
                "detectPose": True,
                "detectPhones": True,
                "detectObjects": True,
                "sessionId": "sess_live_test",
                "timestamp": time.time(),
            }
            t0 = time.time()
            await websocket.send(json.dumps(payload))
            response_raw = await asyncio.wait_for(websocket.recv(), timeout=10.0)
            latency = (time.time() - t0) * 1000
            latencies.append(latency)

            resp = json.loads(response_raw)
            print(f"Frame {i+1} received in {latency:.1f}ms:")
            print(f"  Status: {resp.get('status')}")
            print(f"  Total Persons: {resp.get('totalPersons')}")
            detections = resp.get("detections", [])
            print(f"  Detections Count: {len(detections)}")
            for idx, d in enumerate(detections):
                print(f"    Det {idx+1}: id={d.get('id')}, name={d.get('assignedStudent')}, roll={d.get('assignedRoll')}, status={d.get('verificationStatus')}, activity={d.get('activityLabel')}")

            await asyncio.sleep(0.05)

        avg_lat = sum(latencies) / len(latencies)
        fps = 1000.0 / avg_lat if avg_lat > 0 else 0
        print(f"\nLive WebSocket Stream Summary:")
        print(f"  Average Latency: {avg_lat:.2f} ms")
        print(f"  Effective Processing Rate: {fps:.1f} FPS")

        # Test session reset over websocket
        print("\nSending session reset...")
        await websocket.send(json.dumps({"type": "reset", "sessionId": "sess_live_test"}))
        reset_ack = await asyncio.wait_for(websocket.recv(), timeout=5.0)
        print("Reset Ack received:", reset_ack)

if __name__ == "__main__":
    asyncio.run(test_websocket_stream())

