import sqlite3

conn = sqlite3.connect("classvision_ai.db")
c = conn.cursor()

print("--- Students matching stu_15 or stu_18 ---")
c.execute("SELECT id, name, roll_no FROM students WHERE id IN ('stu_15', 'stu_18')")
for r in c.fetchall():
    print(r)

print("\n--- All StudentCheckIns for sess_live ---")
c.execute("SELECT id, student_id, session_id, verified_method, anonymous_track_id, verification_status, timestamp FROM student_checkins WHERE session_id = 'sess_live'")
for r in c.fetchall():
    print(r)

print("\n--- All StudentAttendance for sess_live ---")
c.execute("SELECT id, student_id, session_id, is_present, verification_status, anonymous_track_id, camera_tracking_status FROM student_attendance WHERE session_id = 'sess_live' AND (is_present = 1 OR anonymous_track_id IS NOT NULL)")
for r in c.fetchall():
    print(r)

conn.close()
