import json
from datetime import datetime, timezone
from pathlib import Path

from parse_findings import parse_data

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"
AFTER_FILE = PROJECT_ROOT / "evidence" / "scan_after.json"

tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
after_findings = parse_data(AFTER_FILE)

for ticket in tickets:
    # only approved fixes (and their duplicates) can be closed
    if ticket["status"] not in ("APPROVED", "DUPLICATE"):
        continue

    still_there = False
    for finding in after_findings:
        if finding["rule_id"] == ticket["rule_id"] and finding["path"] == ticket["path"]:
            still_there = True

    if still_there:
        ticket["status"] = "FIX_FAILED"
    else:
        ticket["status"] = "CLOSED"
        ticket["closed_at"] = datetime.now(timezone.utc).isoformat()
    print(ticket["id"], ticket["status"])

TICKETS_FILE.write_text(json.dumps(tickets, indent=2), encoding="utf-8")