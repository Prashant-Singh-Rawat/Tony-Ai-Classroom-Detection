import sqlite3
import json

conn = sqlite3.connect('classvision_ai.db')
cursor = conn.cursor()
cursor.execute("SELECT results_json FROM lecture_jobs WHERE filename LIKE '%220150%' ORDER BY id DESC LIMIT 1")
data = json.loads(cursor.fetchone()[0])
print(f"Total Segments: {len(data.get('transcript_segments', []))}\n")
for i, s in enumerate(data.get('transcript_segments', [])):
    print(f"{i+1:02d}. [{s['start']:05.1f}s - {s['end']:05.1f}s]: {s['text']}")
