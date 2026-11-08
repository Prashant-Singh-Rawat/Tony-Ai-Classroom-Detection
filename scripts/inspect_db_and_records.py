import sqlite3
from pathlib import Path

db_path = Path("classvision_ai.db")
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

print("--- student_checkins ---")
cursor.execute("SELECT sc.*, s.name, s.roll_no FROM student_checkins sc JOIN students s ON sc.student_id = s.id;")
for r in cursor.fetchall():
    print(" ", r)

print("\n--- student_attendance ---")
cursor.execute("SELECT sa.*, s.name, s.roll_no FROM student_attendance sa JOIN students s ON sa.student_id = s.id;")
for r in cursor.fetchall():
    print(" ", r)

print("\n--- all students (first 10) ---")
cursor.execute("SELECT id, name, roll_no, anonymous_id, qr_code_token FROM students LIMIT 10;")
for r in cursor.fetchall():
    print(" ", r)

conn.close()
