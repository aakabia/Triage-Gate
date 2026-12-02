import json
from pathlib import Path
from code_context import get_code
from datetime import datetime, timezone

# get our root file path, ai decison and tickets file 
PROJECT_ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = PROJECT_ROOT / "evidence" / "tickets.json"
AI_FILE = PROJECT_ROOT / "evidence" / "ai_triage.json"

# create a audit log path 
AUDIT_FILE = PROJECT_ROOT / "evidence" / "audit_log.json"

# takes a ticket and ai decison and prints the findings to the terminal
def show_ticket(ticket, ai):
    print("-" * 80)
    print("Ticket:", ticket["id"], "| Status:", ticket["status"])
    print("Rule:", ticket["rule_id"])
    print("File:", ticket["path"], "lines", ticket["start_line"], "to", ticket["end_line"])
    print()
    print("Flagged code:")
    print(get_code(ticket))
    print()
    print("AI verdict:", ai["verdict"], "| Severity:", ai["severity"])
    print()
    print("Reasoning:", ai["reasoning"])
    print()
    print("AI fix:")
    print(ai["fix_code"])
    print("-" * 80)

# prompts reviewer for a decision 
def ask_decision():
    while True:
        choice = input("Approve (a), Edit (e), Reject (r): ").strip().lower()
        if choice in ("a", "e", "r"):
            return choice
        print("Please type a, e, or r.")


# Takes a ticket, ai decision, reviewer decision, reason and the reviewer to save the the decision to our audit log.
def save_decision(ticket, ai, decision, reason, reviewer):

    words = {"a": "approved", "e": "edited", "r": "rejected", "d": "duplicate"}
   

    entry = {
        "ticket_id": ticket["id"],
        "decision": words[decision],
        "reason": reason,
        "ai_fix": ai["fix_code"],
        "reviewer": reviewer,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }

    if AUDIT_FILE.exists():
        log = json.loads(AUDIT_FILE.read_text(encoding="utf-8"))
    else:
        log = []

    log.append(entry)
    AUDIT_FILE.write_text(json.dumps(log, indent=2), encoding="utf-8")



# Uses show_ticket, ask_decision, and save_decision to prompt a user for a decision for each ticket based on ai review that will be saved to audit_log.json.
# Also identifies duplicate tickets and tags them as duplicate if the scan flagged the same line of code.
def main():
    tickets = json.loads(TICKETS_FILE.read_text(encoding="utf-8"))
    ai_results = json.loads(AI_FILE.read_text(encoding="utf-8"))

    # make sure there is always a reviewer
    reviewer = ""
    while reviewer == "":
        reviewer = input("Reviewer name: ").strip()


    # dict used to check for duplicates 
    seen = {}  

    for ticket in tickets:

        ai = ai_results[ticket["id"]]

        # use a tuple with the ticket path, code start and end line as keys
        key = (ticket["path"], ticket["start_line"], ticket["end_line"])

        # check for dulicates and if they occur tag as duplicate and continue 
        if key in seen:
            print("Duplicate of", seen[key], "- skipping", ticket["id"], "\n")
            save_decision(ticket, ai, "d", "duplicate of " + seen[key], reviewer)
            continue

        # add current ticket id in seen dict 
        seen[key] = ticket["id"]

        # show ticket and ai verdict to reviewer 
        show_ticket(ticket, ai)

        # make a decsion for current ticket base don ai review 
        decision = ask_decision()
        reason = ""

        # if rejected provide a reason 
        if decision != "a":
            reason = input("Reason: ").strip()

        # save to audit_log.json 
        save_decision(ticket, ai, decision, reason, reviewer)
        print("Saved:", decision, "\n")


if __name__ == "__main__":
    main()