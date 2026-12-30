---
name: scan-issue-writer
description: >-
  Use when a workflow or person says "run the security scan" or "create issues
  from this analysis". Turns findings into issues with a cap and no
  duplicates. Not for one bug that someone describes.
metadata:
  author: Geoff
  version: 2.0.0
---

# Scan Issue Writer

Turn scan findings into prioritized, deduplicated, agent-ready GitHub issues
for the autonomous maintenance pipeline. The skill owns the *process*; each
`prompts/scans/<name>.md` owns the *domain* of its scan.

## Inputs

The invoking workflow (or user) supplies:

- **scan_name** — which scan to run; selects `prompts/scans/<scan_name>.md`.
- **max_issues** — hard cap on issues created this run (default 5).
- **priority** — `P0` | `P1` | `P2` | `P3`, applied to every issue filed.

## Which commands to use

The steps below use App Goblin's GitHub helper,
`${CLAUDE_PLUGIN_ROOT}/scripts/github.py`. If that file isn't there, or the
path wasn't filled in for you, take the same step from
[references/without-the-helper.md](references/without-the-helper.md), which
uses `gh api`. Both work in Claude Duet and other cloud sessions, where the
GitHub tool's other commands are refused.

The helper answers in JSON. Exit code 2 means that it didn't take the command.
If you wrote it as it stands here, the helper is an older version, so take that
step from the same page. If it exits with anything else but 0, pass on its
reason and stop: a list you couldn't read isn't an empty one.

## Instructions

### Step 1 — Load the scan definition
Read `prompts/scans/<scan_name>.md`. It defines the tools to run, what counts
as a finding, the severity rubric, and the title-slug prefix (`[scan:<name>]`).
If the repo has no such file and the user handed you an analysis, that's what
you work from. With neither, ask what counts as a finding.

### Step 2 — Run the analysis (read-only)
Execute the scan's tool commands. Never modify code. Record the current SHA
(`SCAN_SHA=$(git rev-parse HEAD)`) — every issue must cite it in its Context
section, and Step 4.5 verifies citations against it.

### Step 3 — Rank and cap
Sort findings by the scan's severity rubric, highest first. Keep at most
`max_issues`. Findings past the cut are NOT silently dropped: list them in a
single run-summary comment (Step 6) so the next scheduled or hopper-dispatched
run can pick them up. Never exceed the cap — the hopper controls volume.

### Step 4 — Dedupe before every create
For each surviving finding, derive its title slug and look for it in the titles
of the open issues:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue list OWNER/REPO
```

- **Exact match, finding still valid** → add a comment with fresh evidence
  ("Still present at `<SHA>`; <tool> confidence …"). Do not create a duplicate:
  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue comment OWNER/REPO NUMBER --body-file FILE
  ```
- **Exact match, evidence changed materially** → change its body:
  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue edit OWNER/REPO NUMBER --body-file FILE
  ```
- **No match** → proceed to Step 5.

Duplicate issues inflate apparent queue depth with fake work — this step is the
single most important behavior for keeping the hopper honest. Other scans may
run concurrently, so read the list again immediately before each create.

### Step 4.5 — Verify every symbol citation (MANDATORY)

A filed issue that names a function which does not exist sends whoever picks
it up hunting for a symbol that was never there. Scan agents paraphrase names
from surrounding code (`_generate_filename` filed as `_unique_filename`,
`verify` as `verify_chain`). Coverage scans are the worst hit:
`--cov-report=term-missing` prints line numbers and no names, so there is
nothing to copy and the gap gets filled by invention.

So the name is a **checked datum**, not prose. Every finding that names a
function, method or class carries it in a `symbol` (or `symbols`) field
alongside `file` and `lines`, and before you create any issue you run:

```bash
printf '%s\n' "$FINDINGS_NDJSON" \
  | SCAN_SHA="$SCAN_SHA" python3 "${CLAUDE_SKILL_DIR}/scripts/verify_scan_citations.py"
```

(`CLAUDE_SKILL_DIR` is this skill's own folder. If it wasn't filled in for you,
use the folder that holds this file. If the repo ships its own, stronger citation verifier — e.g. an AST-based
one — run that instead.) It resolves each name against the blob
**at the scan SHA** and exits non-zero naming every phantom and every citation
it could not check. **A rejected citation must not be filed.** Re-resolve it
against that SHA and cite the real name, or drop the symbol from the finding.
Never substitute the nearest similar-looking name — that is the exact failure
this gate exists to stop. Treat a "not as a definition" warning as a prompt to
re-check which file the symbol really lives in.

A symbol you are *proposing to create* — a refactor target like "extract a
helper named `_reject_seed_conflicts`" — is not a citation. It belongs in the
fix strategy, never in `symbol`, or the gate will correctly reject it.

If the repo's scan workflow also re-verifies the issues a run actually filed
(a post-agent backstop step), skipping this step does not hide a phantom; it
only turns a draft you could have fixed into a red run and a public correction
on an already-filed issue. Run it before every create.

### Step 5 — Write the issue
Fill the canonical `prompts/templates/scan-issue-body.md` completely — all six
components, no placeholders left. If the repo has no such file, write the same
six from `references/issue-body-template.md`. An issue missing any
component gets `needs-spec` instead of `agent-ready`, and the grooming pass
finishes it. (`needs-spec`, not an ad-hoc label like `needs-triage`: it is in
the Ralph picker's default exclude list, so an incomplete issue is never picked
even in a repo that does not require `agent-ready`.) Write the body to a file and create with:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue create OWNER/REPO \
  --title "[scan:<name>] <specific finding>" \
  --body-file /tmp/scan-issue.md \
  --label "<priority>" --label "scan:<name>" --label agent-ready
```

Make sure of each label once per run, before the first create. A label that's
already there stays as it is:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" label ensure OWNER/REPO "scan:<name>" \
  --color c5def5 --description "Filed by the <name> maintenance scan"
```

**A security hole in a public repo doesn't go in a public issue**, because
everyone could read it before it's fixed. Tell the user instead, and count it in
the summary without the details.

### Step 6 — Report
Append a run summary to `$GITHUB_STEP_SUMMARY` (or print it, when run locally):
findings found / created / deduped / capped-and-deferred, each with its issue
number. A clean scan reports zero created and that is a success.

## Examples

### Example 1 — Perf scan finds an N+1
Title: `[scan:perf] N+1 query loading marginalia in entries.list_for_user`
Labels: `P2,scan:perf,agent-ready`. Body cites the SQLAlchemy echo log,
`file:line` at the scanned SHA, and a `selectinload` before/after sketch.

### Example 2 — Dedupe hit
`[scan:dead-code] unused export parseAmount in lib/billing.ts` is already
open as #412 → add a comment: "Still present at `<SHA>`; vulture confidence
100%." No new issue is created.

## Troubleshooting

### Scan tool exits nonzero with no findings
Distinguish "tool crashed" from "clean scan." A genuine crash creates ONE `P1`
issue about the broken tooling (with the command and stderr). A clean scan
creates zero issues — that is success, not failure.

### More findings than max_issues
Never exceed the cap. Summarize the overflow in the Step 6 run summary so the
next run picks it up. Raising throughput is the hopper's job (higher
`max_issues`), not this skill's.
