import asyncio
import base64
import json
import sqlite3
import sys
from pathlib import Path
import cv2
import websockets
import urllib.request

REPO_ROOT = Path(__file__).resolve().parent.parent

def encode_img_to_b64(img):
    _, buf = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return base64.b64encode(buf).decode('utf-8')

async def verify_auto_attendance_ws():
    # Load photo of stu_18
    photo_path = str(REPO_ROOT / 'data' / 'student_photos' / 'stu_18' / 'frontal.jpg')
    img = cv2.imread(photo_path)
    assert img is not None, "Failed to load stu_18 frontal photo"
    
    b64 = encode_img_to_b64(img)
    uri = "ws://127.0.0.1:8000/api/ws/detections"
    print(f"Connecting to WebSocket: {uri} ...")
    
    matched_student = None
    async with websockets.connect(uri) as ws:
        await ws.recv() # init connection greeting message
        
        # Send 6 frames to allow YOLO detection + temporal confirmation (>=3 frames)
        for i in range(1, 7):
            payload = {
                "type": "frame",
                "frame": b64,
                "sessionId": "sess_live",
                "detectPose": True,
                "faceRecognition": True,
            }
            await ws.send(json.dumps(payload))
            raw_resp = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(raw_resp)
            boxes = data.get("detections", [])
            print(f"Frame {i}: received {len(boxes)} detection(s)")
            for b in boxes:
                print(f"  Box {b.get('id')}: status={b.get('verificationStatus')}, name={b.get('studentName')}, roll={b.get('rollNo')}, present={b.get('isPresent')}, sim={b.get('recognitionConfidence')}")
                if b.get("studentName") == "Prashant" and b.get("verificationStatus") == "IDENTITY_VERIFIED":
                    matched_student = b
            await asyncio.sleep(0.08)

    assert matched_student is not None, "Auto face recognition did not yield IDENTITY_VERIFIED for Prashant!"
    print("\n>>> WebSocket Live Stream: Student Prashant successfully auto-identified without modal popup!")

    # Verify SQLite Database Records
    db_path = str(REPO_ROOT / 'classvision_ai.db')
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    c.execute("SELECT id, student_id, is_present, verification_status, anonymous_track_id FROM student_attendance WHERE student_id='stu_18' AND session_id='sess_live'")
    att_row = c.fetchone()
    print(f"Database StudentAttendance: {att_row}")
    assert att_row is not None and att_row[2] == 1, "StudentAttendance was not marked present in DB"

    c.execute("SELECT id, student_id, verified_method, verification_status, anonymous_track_id FROM student_checkins WHERE student_id='stu_18' AND session_id='sess_live'")
    chk_row = c.fetchone()
    print(f"Database StudentCheckIn: {chk_row}")
    assert chk_row is not None and chk_row[2] == 'FACE_RECOGNITION', "StudentCheckIn was not registered via FACE_RECOGNITION"
    conn.close()

    # Verify Roster API endpoint
    roster_url = "http://localhost:8000/api/dataset/attendance/sess_live"
    req = urllib.request.Request(roster_url)
    with urllib.request.urlopen(req) as resp:
        roster_data = json.loads(resp.read().decode('utf-8'))
        students = roster_data.get("roster", [])
        p_record = next((s for s in students if s.get("student_id") == "stu_18"), None)
        print(f"Roster API stu_18 entry: is_present={p_record.get('is_present')}, track={p_record.get('anonymous_track_id')}, status={p_record.get('verification_status')}")
        assert p_record is not None and p_record.get("is_present") is True, "Roster API did not reflect present status"

    print("\n=======================================================")
    print("ALL LIVE AUTOMATIC FACE RECOGNITION & ATTENDANCE CHECKS PASSED!")
    print("=======================================================")

if __name__ == "__main__":
    asyncio.run(verify_auto_attendance_ws())
