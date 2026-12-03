import json
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"

tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))

total = 0
count = 0
for ticket in tickets:
    if "closed_at" in ticket:
        detected = datetime.fromisoformat(ticket["detected_at"])
        closed = datetime.fromisoformat(ticket["closed_at"])
        hours = (closed - detected).total_seconds() / 3600
        total = total + hours
        count = count + 1
        print(ticket["id"], round(hours, 2), "hours")

print("MTTR:", round(total / count, 2), "hours")
