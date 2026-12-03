import json
import sys
from pathlib import Path

from parse_findings import parse_data

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"
AUDIT_FILE = PROJECT_ROOT / "evidence" / "audit_log.json"
SCAN_FILE = PROJECT_ROOT / "evidence" / "scan_after.json"

tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
audit = json.loads(AUDIT_FILE.read_text(encoding="utf-8"))
findings = parse_data(SCAN_FILE)

# tickets a human approved (duplicates count as covered)
approved_ids = []
for entry in audit:
    if entry["decision"] in ("approved", "duplicate"):
        approved_ids.append(entry["ticket_id"])

problems = []
for ticket in tickets:
    # only checking closed tickets 
    if ticket["status"] != "CLOSED":
        continue

    # checking if ticket is marked as closed but not marked as approved or duplicate by a human from our audit log 
    if ticket["id"] not in approved_ids:
        problems.append(ticket["id"] + " closed without human approval")

    # checking if our current ticket is marked as closed but still being reported in our scan after findings
    for finding in findings:
        if finding["rule_id"] == ticket["rule_id"] and finding["path"] == ticket["path"]:
            problems.append(ticket["id"] + " closed but still in the scan")

if problems:
    print("GATE FAILED:", problems)
    sys.exit(1)

print("GATE PASSED")