import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"
AUDIT_FILE = PROJECT_ROOT / "evidence" / "audit_log.json"

tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
log = json.loads(AUDIT_FILE.read_text(encoding="utf-8"))


# create empty dict for check 
status_by_id = {}

# fill dict keys with ticket_id as keys and the decisions as values from our audit log 
for entry in log:
    status_by_id[entry["ticket_id"]] = entry["decision"].upper()

# map values back to tickets in order to update the status 
for ticket in tickets:
    if ticket["id"] in status_by_id:
        ticket["status"] = status_by_id[ticket["id"]]

# update the tickets file and print for validation 
TICKETS_FILE.write_text(json.dumps(tickets, indent=2), encoding="utf-8")
print("Updated", len(status_by_id), "tickets")