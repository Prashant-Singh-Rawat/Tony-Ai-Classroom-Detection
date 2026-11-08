import sqlite3

conn = sqlite3.connect('classvision_ai.db')
c = conn.cursor()
c.execute("PRAGMA table_info(student_attendance);")
att_cols = [r[1] for r in c.fetchall()]
print('student_attendance columns:', att_cols)

c.execute("PRAGMA table_info(student_checkins);")
chk_cols = [r[1] for r in c.fetchall()]
print('student_checkins columns:', chk_cols)

print('\n=== student_attendance rows ===')
c.execute(f"SELECT * FROM student_attendance WHERE session_id='sess_live'")
for r in c.fetchall():
    print(dict(zip(att_cols, r)))

print('\n=== student_checkins rows ===')
c.execute(f"SELECT * FROM student_checkins WHERE session_id='sess_live'")
for r in c.fetchall():
    print(dict(zip(chk_cols, r)))

conn.close()
