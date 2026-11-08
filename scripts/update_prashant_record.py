import sqlite3

conn = sqlite3.connect("classvision_ai.db")
c = conn.cursor()
c.execute("""
UPDATE student_attendance 
SET is_present = 1, verification_status = 'VERIFIED', anonymous_track_id = 'anon_001', camera_tracking_status = 'TRACKED'
WHERE student_id = 'stu_18' AND session_id = 'sess_live';
""")
c.execute("""
UPDATE student_checkins 
SET anonymous_track_id = 'anon_001', verification_status = 'VERIFIED'
WHERE student_id = 'stu_18' AND session_id = 'sess_live';
""")
conn.commit()

c.execute("SELECT * FROM student_attendance WHERE student_id='stu_18';")
print("Prashant attendance now:", c.fetchall())
c.execute("SELECT * FROM student_checkins WHERE student_id='stu_18';")
print("Prashant checkin now:", c.fetchall())
conn.close()

