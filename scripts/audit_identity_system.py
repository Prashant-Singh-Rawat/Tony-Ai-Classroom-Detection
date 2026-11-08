import sqlite3
import json

conn = sqlite3.connect('classvision_ai.db')
c = conn.cursor()

tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print("Tables:", tables)

for t in ['students', 'student_checkins', 'student_attendance', 'student_audit_logs', 'qr_credentials']:
    if t in tables:
        cols = [col[1] for col in c.execute(f"PRAGMA table_info({t})").fetchall()]
        print(f"\n--- Table {t} ({len(cols)} columns) ---")
        print("Columns:", cols)
        count = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print("Row count:", count)
        rows = c.execute(f"SELECT * FROM {t} LIMIT 3").fetchall()
        print("Sample rows:", rows)

print("\n--- Prashant records in students ---")
prashant = c.execute("SELECT id, name, roll_no, email, photo_url, is_active FROM students WHERE roll_no='18' OR name LIKE '%Prashant%'").fetchall()
print(prashant)

print("\n--- Roll number duplicates in students ---")
dups = c.execute("SELECT roll_no, COUNT(*) as cnt FROM students GROUP BY roll_no HAVING cnt > 1").fetchall()
print("Duplicates:", dups)

print("\n--- Active tracks in student_attendance ---")
tracks = c.execute("SELECT session_id, student_id, anonymous_track_id, verification_status, is_present FROM student_attendance WHERE anonymous_track_id IS NOT NULL").fetchall()
print("Track associations:", tracks)
print("\n--- sess_live Attendance & Checkins ---")
print("Attendance:")
for r in c.execute("SELECT * FROM student_attendance WHERE session_id='sess_live'").fetchall():
    print(r)
print("\nCheckins:")
for r in c.execute("SELECT * FROM student_checkins WHERE session_id='sess_live'").fetchall():
    print(r)
print("\nStudent stu_001 vs stu_18:")
print(c.execute("SELECT * FROM students WHERE id IN ('stu_001', 'stu_18')").fetchall())
print("\n--- Indices on students ---")
indices = c.execute("PRAGMA index_list('students')").fetchall()
print("Indices:", indices)
for idx in indices:
    info = c.execute(f"PRAGMA index_info('{idx[1]}')").fetchall()
    print(idx[1], "is unique:", idx[2], "columns:", info)
