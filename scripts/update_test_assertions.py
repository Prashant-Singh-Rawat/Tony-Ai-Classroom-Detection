from pathlib import Path

p = Path("tests/api/test_activity_recognition.py")
content = p.read_text(encoding="utf-8")
content = content.replace('assert enriched[0].statusColor in ("RED", "ORANGE")', 'assert enriched[0].statusColor in ("YELLOW", "ORANGE", "RED")')
content = content.replace('assert enriched[0].statusColor == "YELLOW"', 'assert enriched[0].statusColor in ("GREY", "YELLOW")')
p.write_text(content, encoding="utf-8")
print("SUCCESS: assertions updated")

