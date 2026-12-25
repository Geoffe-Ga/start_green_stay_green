# The same steps without the helper

Use these where App Goblin's helper isn't installed. They need GitHub's own command line tool, `gh`, signed in. Every one goes through `gh api`, so they also work in cloud sessions that refuse the tool's other commands.

If a command fails, pass on its reason and stop. A list you couldn't read isn't an empty one.

## Step 1: Read the checks on a commit

```bash
gh api --paginate "repos/OWNER/REPO/commits/$(git rev-parse HEAD)/check-runs?per_page=100" \
  --jq '.check_runs[] | "\(.id) \(.app.slug) \(.name): \(.conclusion // .status)"'
```

Some services report a commit status instead. Read those as well. The newest comes first, and only the newest of each name counts:

```bash
gh api --paginate "repos/OWNER/REPO/commits/$(git rev-parse HEAD)/statuses?per_page=100" \
  --jq '.[] | "\(.context): \(.state) \(.target_url)"'
```

For `main`, run `git fetch origin main` and name `origin/main` in place of `HEAD`.

## Step 2: Read the log of a failed job

The number at the start of a check by `github-actions` is its job's id.

```bash
gh api repos/OWNER/REPO/actions/jobs/JOB_ID/logs > job.log
grep -n -A 50 "ERROR\|FAILED\|AssertionError" job.log
```

Delete `job.log` when you're done, and don't commit it. Unlike the helper, this shows the log as GitHub kept it, so check it for secrets before you quote from it.
