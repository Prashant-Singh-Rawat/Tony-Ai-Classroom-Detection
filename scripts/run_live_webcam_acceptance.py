import asyncio
import cv2
import json
import os
import sys
import time
import websockets
import urllib.request

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

WS_URL = "ws://127.0.0.1:8000/api/ws/detections"
HTTP_URL = "http://127.0.0.1:8000"

def encode_frame(frame):
    import base64
    _, buf = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return base64.b64encode(buf).decode('utf-8')

async def run_step(ws, step_name, instruction, duration_sec=5, save_screenshot_path=None):
    print(f"\n=======================================================")
    print(f"STEP: {step_name}")
    print(f"INSTRUCTION: {instruction}")
    print(f"Starting in 2 seconds... Get ready!")
    print(f"=======================================================")
    time.sleep(2)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("ERROR: Could not open webcam.")
        return None

    last_response = None
    start_t = time.time()
    best_frame = None

    while time.time() - start_t < duration_sec:
        ret, frame = cap.read()
        if not ret:
            continue
        best_frame = frame.copy()
        b64 = encode_frame(frame)
        msg = {
            "type": "frame",
            "frame": b64,
            "sessionId": "sess_live",
            "detectPose": True,
            "faceRecognition": True,
        }
        await ws.send(json.dumps(msg))
        raw_res = await ws.recv()
        last_response = json.loads(raw_res)

        # Print live status
        total_p = last_response.get("totalPersons", 0)
        dets = last_response.get("detections", [])
        act_labels = [d.get("activityLabel") for d in dets]
        names = [d.get("studentName") for d in dets if d.get("studentName")]
        fps = last_response.get("processingFps", 0)
        print(f"[{time.time()-start_t:.1f}s] Persons: {total_p} | Activities: {act_labels} | Names: {names} | FPS: {fps:.1f}", end="\r")
        time.sleep(0.1)

    print()
    cap.release()

    if save_screenshot_path and best_frame is not None:
        os.makedirs(os.path.dirname(save_screenshot_path), exist_ok=True)
        cv2.imwrite(save_screenshot_path, best_frame)
        print(f"Saved snapshot to: {save_screenshot_path}")

    return last_response

async def main():
    print("ClassVision AI — Physical Webcam Acceptance Test Harness")
    print("Connecting to live backend WebSocket...")

    async with websockets.connect(WS_URL) as ws:
        init_msg = await ws.recv()
        print("WebSocket connected:", init_msg)

        # Test 1: Empty Camera
        res1 = await run_step(
            ws,
            "1. Empty Camera",
            "Ensure nobody is in front of the camera and no person-like object is visible.",
            duration_sec=3,
            save_screenshot_path="C:/Users/prash/.gemini/antigravity/brain/e7cd6bf8-c77c-49e9-a89f-4909ad773aa7/screenshots/acceptance/step_01_empty_camera.jpg"
        )

        # Check model switch
        print("\nChecking Dynamic Model Switching...")
        req = urllib.request.Request(
            f"{HTTP_URL}/api/vision/model/switch",
            data=json.dumps({"detection_model": "yolo26n", "pose_model": "yolo26n-pose"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req) as r:
            m_data = json.loads(r.read().decode())
            print("Model Status:", m_data)

if __name__ == "__main__":
    asyncio.run(main())

