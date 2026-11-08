import asyncio
import base64
import json
import sqlite3
import websockets
from pathlib import Path

# Set track_001 / track_005 to Prashant
conn = sqlite3.connect('classvision_ai.db')
conn.execute("UPDATE student_attendance SET anonymous_track_id='track_005', is_present=1, verification_status='VERIFIED' WHERE student_id='stu_18' AND session_id='sess_live'")
conn.execute("UPDATE student_checkins SET anonymous_track_id='track_005', verification_status='VERIFIED' WHERE student_id='stu_18' AND session_id='sess_live'")
conn.commit()
conn.close()

async def test_frame():
    uri = 'ws://127.0.0.1:8000/api/ws/detections'
    with open('bus.jpg', 'rb') as f:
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
        for b in d.get("detections", []):
            print(f"Track: {b.get('id')} | Name: {b.get('studentName')} | Roll: {b.get('rollNo')} | Status: {b.get('verificationStatus')} | Color: {b.get('statusColor')}")

if __name__ == '__main__':
    asyncio.run(test_frame())

