---
name: git-workflow
description: >-
  Use when creating an issue, starting new work, making a branch, committing,
  or opening a PR. Takes a change from an issue to a merged PR. Not for
  reviewing a PR or answering feedback.
metadata:
  author: Geoff
  version: 2.0.0
---

# Git Workflow

Issue-first development: every change starts with an issue, flows through a branch, and lands via a PR. Long texts go in files, never inline in a command.

## Which commands to use

The steps below use App Goblin's GitHub helper, `${CLAUDE_PLUGIN_ROOT}/scripts/github.py`. If that file isn't there, or the path wasn't filled in for you, take the same step from [references/without-the-helper.md](references/without-the-helper.md), which uses `gh api`. Both work in Claude Duet and other cloud sessions, where the GitHub tool's other commands are refused.

The helper answers in JSON. Exit code 2 means that it didn't take the command. If you wrote it as it stands here, the helper is an older version, so take that step from the same page. If it exits with anything else but 0, pass on its reason and stop: a list you couldn't read isn't an empty one.

## Instructions

### Step 1: Check for Existing Issue

Before any work, read the titles of every issue, open and closed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue list OWNER/REPO --state all
```

- If an open issue covers the work, reference it and skip to Step 4.
- If a closed one does, tell the user before you go on.
- If no issue exists, confirm with the user before creating one.

### Step 2: Label Hygiene

The list from Step 1 shows the labels this repo's issues carry.

- Use one of those if it fits.
- Create a new label only if no similar one exists. If the name is already taken, this leaves that label as it is:
  ```bash
  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" label ensure OWNER/REPO "label-name" --description "What it covers" --color 0e8a16
  ```

### Step 3: Create Issue via Template File

Write the issue body to a file, then file the issue with it:

```bash
mkdir -p plans/github-issues
# Write body to plans/github-issues/ISSUE_slug.md
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue create OWNER/REPO \
  --title "type(scope): Brief description" \
  --body-file plans/github-issues/ISSUE_slug.md \
  --label "label1" --label "label2"
```

See `references/templates.md` for the issue body structure.

The answer holds the issue's `number`. Use it for branch naming and commit references.

### Step 4: Branch from Issue

Create a branch referencing the issue number:

```bash
git checkout -b type/short-description-NNN
```

Branch type prefixes:
- `feat/` — new feature
- `fix/` — bug fix
- `chore/` — maintenance, deps, config
- `docs/` — documentation only

Example: `feat/add-user-search-42`, `fix/pagination-offset-87`

### Step 5: Commit via Message File

Write the commit message to a temp file, then commit with `-F`:

```bash
# Write message to plans/github-issues/COMMIT_NNN_slug.md
git commit -F plans/github-issues/COMMIT_NNN_slug.md
```

Use conventional commit format in the message. See `references/templates.md` for the commit message structure.

### Step 6: PR via Template File

Write the PR body to a file, push the branch, then open the PR:

```bash
# Write body to plans/github-issues/PR_NNN_slug.md
git push -u origin type/short-description-NNN
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" pull open OWNER/REPO type/short-description-NNN \
  --title "type(scope): Brief description" \
  --body-file plans/github-issues/PR_NNN_slug.md
```

If the branch already has an open PR, the answer is that one, with `"created": false`.

The PR body must include `Closes #NNN` to auto-close the issue on merge. See `references/templates.md` for the PR body structure.

### Step 7: Post-Merge Cleanup

After the PR merges:

```bash
# Switch back to main and pull
git checkout main && git pull

# Delete the local branch
git branch -d type/short-description-NNN

# Verify the issue auto-closed: its "state" is "closed"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue read OWNER/REPO NNN
```

## Examples

### Example 1: Feature Development from Scratch

User asks: "Add a /health endpoint to the API."

**Search for existing issue:**
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue list acme/api --state all
# No title is about a health endpoint. "enhancement" is one of the labels in use.
```

**Confirm with user**, then write `plans/github-issues/ISSUE_health-endpoint.md`:
```markdown
## Problem

The API has no health check endpoint. Load balancers and monitoring tools
need a lightweight endpoint to verify the service is running.

## Proposed Solution

Add a `GET /health` endpoint that returns `200 OK` with a JSON body
containing service status and version.

## Acceptance Criteria

- [ ] `GET /health` returns 200 with `{"status": "ok", "version": "x.y.z"}`
- [ ] Response time under 50ms (no DB calls)
- [ ] Endpoint is unauthenticated
```

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue create acme/api \
  --title "feat(api): Add /health endpoint" \
  --body-file plans/github-issues/ISSUE_health-endpoint.md \
  --label "enhancement"
# "number": 52
```

**Branch and work:**
```bash
git checkout -b feat/add-health-endpoint-52
# ... implement the feature ...
```

**Commit via file** — write `plans/github-issues/COMMIT_52_health-endpoint.md`:
```
feat(api): add /health endpoint

Add lightweight health check endpoint for load balancer and monitoring
integration. Returns service status and version without hitting the
database.

Refs #52
```

```bash
git commit -F plans/github-issues/COMMIT_52_health-endpoint.md
```

**PR via file** — write `plans/github-issues/PR_52_health-endpoint.md`:
```markdown
## Summary

Add a `GET /health` endpoint that returns service status and version
for load balancer health checks.

## Changes

- Added `GET /health` route in `src/routes/health.ts`
- Returns `{"status": "ok", "version": "1.2.0"}`
- No authentication required, no database calls

## Test Plan

- [ ] `curl localhost:3000/health` returns 200
- [ ] Response body matches expected schema
- [ ] Response time under 50ms

Closes #52
```

```bash
git push -u origin feat/add-health-endpoint-52
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" pull open acme/api feat/add-health-endpoint-52 \
  --title "feat(api): Add /health endpoint" \
  --body-file plans/github-issues/PR_52_health-endpoint.md
```

### Example 2: Work Where Issue Already Exists

User asks: "Fix the broken pagination on the users list."

**Search for existing issue:**
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" issue list acme/api --state all
# Found: #87, open, "bug: Users list pagination returns duplicates"
```

Issue #87 already exists — skip issue creation, go straight to branching:

```bash
git checkout -b fix/pagination-offset-87
# ... fix the bug ...
```

**Commit via file** — write `plans/github-issues/COMMIT_87_pagination-fix.md`:
```
fix(users): correct pagination offset calculation

Off-by-one error in offset: page * limit should be (page - 1) * limit
since pages are 1-indexed.

Fixes #87
```

```bash
git commit -F plans/github-issues/COMMIT_87_pagination-fix.md
```

**PR via file** — write `plans/github-issues/PR_87_pagination-fix.md`:
```markdown
## Summary

Fix off-by-one pagination bug causing duplicate items across pages.

## Changes

- Fixed offset calculation in `src/services/users.ts:45`
- `offset = (page - 1) * limit` instead of `page * limit`

## Test Plan

- [ ] Page 1 and page 2 return no overlapping items
- [ ] Last page returns correct number of items
- [ ] Single-page result sets unaffected

Closes #87
```

```bash
git push -u origin fix/pagination-offset-87
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/github.py" pull open acme/api fix/pagination-offset-87 \
  --title "fix(users): Correct pagination offset" \
  --body-file plans/github-issues/PR_87_pagination-fix.md
```

## Troubleshooting

### Error: No matching labels found

If none of the labels in use is relevant:
1. Check if the repo uses a different labeling convention (e.g., `type:bug` vs `bug`).
2. Create a new label only after confirming no similar one exists.
3. Use descriptive names and colors consistent with existing labels.

### Error: Issue already exists for this work

If the list has a matching issue:
1. Read the existing issue to confirm it covers the same scope.
2. If it does, reference it directly — do not create a duplicate.
3. If it's related but different, create a new issue and cross-reference.

### Error: PR description file path issues

If the helper says it can't read text from the body file:
1. Verify the file exists: `ls plans/github-issues/PR_NNN_slug.md`
2. Check for typos in the path — the directory may be `plan/` or `plans/`.
3. Save the file as UTF-8.

### Error: The repo is out of reach

The helper exits with 3 when GitHub doesn't let this session see the repo. Say which repo it is, and ask the user to connect it. Don't file the work anywhere else.
