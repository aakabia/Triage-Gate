# Triage Gate

AI-assisted vulnerability triage with a human in the loop, and a CI gate that refuses to trust a "fixed" claim unless it is backed by evidence.

**Project:** P2, AI-Assisted Triage and Fix Review with Human Validation (Revature training)
**Author:** Aziz Kabia

## What it does

1. Scans a deliberately vulnerable Flask app with Semgrep.
2. Turns each finding into a ticket with a stable ID.
3. Asks an AI model (Claude) to triage each ticket into structured JSON: severity, verdict, reasoning and a proposed fix.
4. Forces a human to approve, edit or reject every AI result. Every decision goes into an audit log.
5. Applies only the human-approved fixes, on a git branch.
6. Re-scans and closes a ticket only if a human approved it **and** the finding is gone from the new scan.
7. A GitHub Actions workflow repeats the check independently on every push and pull request. If a ticket is closed without approval, or its finding is still in the scan, the check goes red.

The AI never closes anything by itself.

## Pipeline at a glance

| Stage | Script | Automated? |
|---|---|---|
| Scan | Semgrep in Docker | Yes |
| Tickets | `triage/tickets.py` | Yes |
| AI triage | `triage/run_triage.py` | Yes |
| Human review | `triage/review.py` | **No, a person decides** |
| Sync status | `triage/update_status.py` | Yes |
| Apply approved fixes | `triage/apply_fixes.py` | Yes |
| Re-scan and verify | Semgrep + `triage/verify.py` | Yes |
| MTTR | `triage/mttr.py` | Yes |
| Gate | `triage/gate.py` and GitHub Actions | Yes |

## Repository layout

```
target_app/app.py              the vulnerable Flask app
flask-exposed-secret.yaml      custom Semgrep rule (hardcoded Flask SECRET_KEY)
triage/                        all pipeline scripts (kept flat on purpose)
evidence/
  scan_before.json             baseline scan
  scan_after.json              scan after the approved fixes
  tickets.json                 one ticket per finding, with status
  ai_raw/                      untouched AI API response for each ticket
  ai_triage.json               the AI results in one file
  audit_log.json               every human decision
.github/workflows/triage-gate.yml   the CI gate
```

## Setup

You need Python 3, Docker and git.

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root with your key. It is git-ignored, so never commit it:

```
ANTHROPIC_API_KEY=your-key-here
```

### How the scan runs

The official scans use the Docker image `semgrep/semgrep` (Semgrep 1.186.0), with the same config before and after:

```
docker run --rm --user "$(id -u):$(id -g)" -v "${PWD}:/src" semgrep/semgrep semgrep scan --config flask-exposed-secret.yaml --config p/python --json --output evidence/scan_before.json target_app
```

- `--rm` removes the container when it finishes.
- `-v "${PWD}:/src"` shares the current folder with the container. Run it from the project root.
- `--user "$(id -u):$(id -g)"` makes the output file belong to you instead of root.
- Semgrep scans only files tracked by git, so staged or committed files are required.

## How the pieces work

### Findings and tickets

- The scan found 9 findings on 6 lines. One line can trigger several rules.
- Semgrep's JSON shows `lines` and `fingerprint` as "requires login" without an account, so the code is read from the source file using the reported line numbers.
- CWE and OWASP only appear in rule metadata, and their shape varies (string, list or missing), so the parser normalizes them to lists.
- Each ticket gets an ID: the first 10 characters of the SHA-256 hash of `rule_id | path | flagged code (whitespace normalized)`. The ID stays the same when line numbers shift, but changes if the flagged code itself is edited.
- Statuses: `OPEN`, `APPROVED`, `REJECTED`, `DUPLICATE`, `CLOSED`, `FIX_FAILED`.

### AI triage

- Model: `claude-sonnet-5-5`, through the Anthropic API, using a tool call so the answer arrives as structured fields: `summary`, `severity`, `verdict`, `reasoning`, `fix_code`.
- Sonnet 5.5 rejects forced tool use (`tool_choice` of type `tool` or `any` returns a 400 error). The script uses `tool_choice: auto` plus `strict: true` on the tool, then looks for the `tool_use` block in the reply.
- The raw API response for each ticket is saved in `evidence/ai_raw/` and never edited. The combined results are in `evidence/ai_triage.json`.
- The AI can answer slightly differently between runs.

### Human review

`triage/review.py` shows each ticket: the rule, file and lines, the flagged code, and the AI's verdict, reasoning and fix. The reviewer types `a` (approve), `e` (edit) or `r` (reject). A reason is requested for anything other than approve.

- Tickets on exactly the same file and lines as an earlier ticket are logged automatically as a duplicate of the first one, so the same spot is reviewed once.
- Every decision is appended to `evidence/audit_log.json` with the ticket ID, decision, reason, the AI's original fix, the reviewer's name and a UTC timestamp.
- `update_status.py` then copies the decisions onto each ticket's `status` in `tickets.json`. The audit log stays the source of truth. Do not run `update_status.py` after `verify.py`, because it resets the statuses.

### Applying fixes

`triage/apply_fixes.py` takes the `APPROVED` tickets, sorts them from the highest line number to the lowest, and replaces each flagged line range with the AI's fix. Working bottom to top keeps the line numbers of the remaining fixes correct. After applying:

```
python -m py_compile ../target_app/app.py     # confirms the file is still valid Python (prints nothing if fine)
git add ../target_app/app.py                  # Semgrep only scans git-tracked files
```

### Verification

`triage/verify.py` reads the new scan. For each `APPROVED` or `DUPLICATE` ticket, if the same rule still fires in the same file the ticket is marked `FIX_FAILED`; otherwise it is marked `CLOSED` and `closed_at` is recorded. Matching on rule and file, not on the ticket ID, avoids a failed fix looking "gone" just because editing the code changed the ID.

### The CI gate

`triage/gate.py` and `.github/workflows/triage-gate.yml`:

- On every push and pull request, GitHub starts a clean Linux machine, installs Semgrep 1.186.0, runs a fresh scan into `evidence/scan_after.json`, then runs `gate.py`.
- The gate fails (exit code 1) only for `CLOSED` tickets it cannot justify: no recorded human approval in the audit log, or the finding is still present in the fresh scan.
- Open and rejected tickets never fail the gate. A green build means the closures are legitimate. It does not mean the app is secure.
- The check runs after a push. It only blocks merging if branch protection requires the check to pass.

**Seeing the CI result:** repo, **Actions** tab, click the Triage Gate run, click the `gate` job, expand **Run the gate**. It prints `GATE PASSED` or `GATE FAILED` with the reasons.

**Proving the gate can fail:** change a ticket such as `92d399f1e2` (the rejected secret key ticket) from `REJECTED` to `CLOSED` in `evidence/tickets.json`. Run `python triage/gate.py` and it prints `GATE FAILED` with two reasons (closed without approval, and still in the scan). The same change pushed to a branch turns the CI run red. Undo it with `git restore evidence/tickets.json`. This was done on a throwaway branch, which was deleted afterward.

## Results

| | |
|---|---|
| Findings in the baseline scan | 9 |
| Tickets approved by a human | 4 |
| Tickets logged as duplicates of an approved one | 3 |
| Tickets rejected by a human | 2 |
| Closed after verification | 7 |
| Still open | 2 |
| MTTR, live demo run | 0.18 hours (about 11 minutes) |
| Elapsed time on the original build | about 119 hours, spread over several days with breaks, so it overstates the real work |

The MTTR is the average of `closed_at` minus `detected_at` over the closed tickets. The demo figure is the fair one, because detect, triage, review, fix and verify happened in one sitting. It does not include the time spent building the pipeline.

### Where the human caught the AI

- **SQL injection fix (ticket `14c40c4afe`):** the AI changed the query to use a `?` placeholder but only edited the flagged line. The next line, `db.execute(query)`, still passed no value, so the endpoint would crash with a wrong number of bindings error. The scanner would likely have stopped flagging it, so the scan alone would have called it fixed. The human rejected it: the fix must also pass the parameter to `execute`.
- **Hardcoded secret key (ticket `92d399f1e2`):** the AI proposed reading the key from `os.environ`, but gave no way to supply the value. The human rejected it and asked for a `.env` file loaded with `python-dotenv`.

Both rejections, with the reviewer's reasons and the AI's original fixes, are in `evidence/audit_log.json`.

## Reproducing the demo

Run this on a separate branch so the original evidence is untouched. The demo moves the old evidence aside on that branch only.

```
# 1. new demo branch from dev (pick a name that does not exist yet, e.g. demo2/run)
git checkout dev
git pull origin dev
git checkout -b demo2/run

# 2. restore the vulnerable app and rule file from the baseline tag
git checkout baseline-vulnerable -- target_app flask-exposed-secret.yaml

# 3. move the old evidence aside and start with an empty folder
git mv evidence evidence_original
mkdir evidence

# 4. baseline scan (from the project root)
docker run --rm --user "$(id -u):$(id -g)" -v "${PWD}:/src" semgrep/semgrep semgrep scan --config flask-exposed-secret.yaml --config p/python --json --output evidence/scan_before.json target_app

# 5. tickets, AI triage, human review, status sync, apply fixes
cd triage
python tickets.py
python run_triage.py
python review.py
python update_status.py
python apply_fixes.py

# 6. check the fixed app and stage it
python -m py_compile ../target_app/app.py
git add ../target_app/app.py

# 7. after scan (from the project root)
cd ..
docker run --rm --user "$(id -u):$(id -g)" -v "${PWD}:/src" semgrep/semgrep semgrep scan --config flask-exposed-secret.yaml --config p/python --json --output evidence/scan_after.json target_app

# 8. verify, measure, gate
cd triage
python verify.py
python mttr.py
python gate.py
```

Notes:
- Run each script from the folder shown. The Docker scans run from the project root, the Python scripts from `triage/`.
- `tickets.py` and `run_triage.py` refuse to overwrite existing output, which is why the old evidence is moved first.
- The AI step makes 9 API calls.
- Use a branch name that does not exist yet each time you replay the demo. The first demo run from this project is saved on the `demo/run` branch and is not merged.

## Limitations

- **The built-in ruleset missed the hardcoded secret.** `p/python` alone did not flag the `SECRET_KEY`, so a custom rule (`flask-exposed-secret.yaml`) was written. The rule's OWASP mapping should be double-checked.
- **Fixes only replace the flagged lines.** A fix that needs a change on a neighboring line, like the SQL example, is incomplete. This is why the human review exists.
- **Two findings stay open.** The secret key and SQL tickets were rejected, and fixing them by hand was left out of scope.
- **Duplicate handling trusts the first ticket.** A `duplicate` log entry is counted as covered without checking the first ticket's decision. In practice the "still in the scan" check catches an unfixed duplicate.
- **Matching is by rule and file,** so if a rule fires twice in the same file on different lines, fixing one would still count as failed.
- **The gate does not block merges by itself.** That needs a branch protection rule requiring the check.
- **Ticket IDs change when the flagged code is edited,** which is why verification does not rely on IDs alone.
- **The AI is not deterministic.** A rerun may give slightly different fixes, so review decisions are not guaranteed to repeat.
- **Scope:** a single small app, a single scanner, one AI model, and a local audit log with no authentication of the reviewer's name.

## Git commands used in this project

| Command | Purpose |
|---|---|
| `git status` | see what changed |
| `git diff <file>` | see the exact edits (`git --no-pager diff` skips the pager) |
| `git restore <file>` | undo changes to a file |
| `git checkout -b <branch>` | create and switch to a branch |
| `git checkout <branch>` | switch branch |
| `git add <files>` | stage files |
| `git commit -m "title" -m "details"` | commit with a title and description |
| `git push -u origin <branch>` | push a new branch and set its upstream |
| `git pull origin dev` | update the local branch from GitHub's `dev` |
| `git log --oneline` | short commit history |
| `git tag -a <name> -m "..."` and `git push origin <name>` | create and publish an annotated tag |
| `git checkout <tag> -- <paths>` | restore files from a tag |
| `git mv <old> <new>` | rename or move a tracked file or folder |
| `git branch -D <branch>` | delete a local branch |
| `git push origin --delete <branch>` | delete a branch on GitHub |

Workflow used: feature branches, pull requests into `dev`, and a `baseline-vulnerable` tag marking the vulnerable app and its first scan.
