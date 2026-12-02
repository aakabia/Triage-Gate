import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"

tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))


def get_line(ticket):
    return ticket["start_line"]


approved = []
for ticket in tickets:
    if ticket["status"] == "APPROVED":
        approved.append(ticket)

# highest line first, so edits don't shift the lines of later fixes
approved.sort(key=get_line, reverse=True)

# for ticket in approved:
#     print(ticket["id"], ticket["path"], ticket["start_line"], ticket["end_line"])


AI_FILE = PROJECT_ROOT / "evidence" / "ai_triage.json"
ai_results = json.loads(AI_FILE.read_text(encoding="utf-8"))


app_file = PROJECT_ROOT / "target_app" / "app.py"
lines = app_file.read_text(encoding="utf-8").splitlines()

for ticket in approved:
    fix = ai_results[ticket["id"]]["fix_code"]
    start = ticket["start_line"]
    end = ticket["end_line"]
    lines[start - 1:end] = fix.splitlines()
    print("Applied fix for", ticket["id"])

app_file.write_text("\n".join(lines) + "\n", encoding="utf-8")