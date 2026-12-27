---
name: stay-green
description: >-
  Use when writing a feature, fixing a bug, or doing any development work. A
  failing test first, then the code, then the repo's one check script before
  every push. Not for a check that failed on GitHub.
metadata:
  author: Geoff
  version: 3.0.0
---

# Stay Green

Work passes four gates in order: a failing test, the repo's check script, GitHub's checks, and Claude's review. This page covers the first two. `ci-debugging` has the third, and `address-feedback` the fourth. If a gate fails, go back to the first one and fix the cause. Never make the gate easier.

## Instructions

### Gate 1: a failing test, then the code

Write the test first, and see it fail for the reason you expect. A bug's test reproduces the bug before you touch the fix. Then write just enough to pass it, and tidy up while it stays green.

Run only the tests you're working on, with `./scripts/test.sh PATH` or the test runner's own selector. The whole suite belongs to Gate 2.

### Gate 2: the check script, once

```bash
./scripts/check-all.sh
```

Run it when Gate 1 is green and before you push. In a repo with a script for each side, run the side you changed. Without one, `pre-commit run --all-files` is Gate 2. The repo's config says which tools and thresholds count. Let its formatter fix what it owns.

- **Run each thing once.** The commit hooks check your staged files again anyway, so a full `pre-commit` run on top of the script earns nothing. The exceptions are a wide rename, a type error that may cross files, and a change to the hooks themselves.
- **Check that the push hook is there,** if the repo declares one: `.git/hooks/pre-push`. `pre-commit install` adds it only when the config lists it. A push that prints no hook output means that it's missing.
- **Leave the script's own safeguards alone.** If another full run holds the lock, wait for it. A failure seen while two full runs shared a worktree isn't proven until it fails alone.
- **A flaky test is worse than no test.** Fix its cause, decouple it, or take it out and say why. Never retry, skip or quarantine it.

### After the push

If Claude reviews the repo's pull requests, green checks aren't the end. The newest verdict on the commit you pushed has to be `LGTM`, or `COMMENTS` with each comment filed as an issue. `await-claude-review` waits for it without polling, and `address-feedback` acts on it.
