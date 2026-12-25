# The same steps without the helper

Use these where App Goblin's helper isn't installed. They need GitHub's own command line tool, `gh`, signed in. Every one goes through `gh api`, so they also work in cloud sessions that refuse the tool's other commands.

If a command fails, pass on its reason and stop. Comments you couldn't read aren't "no comments".

## Step 1: Pin the commit

```bash
gh api repos/OWNER/REPO/pulls/NUMBER --jq '.head.ref, .head.sha'
gh api repos/OWNER/REPO/commits/COMMIT --jq .commit.committer.date
```

## Step 4: Read the comments

```bash
gh api --paginate 'repos/OWNER/REPO/issues/NUMBER/comments?per_page=100' \
  --jq '.[] | {author: .user.login, at: .created_at, edited: (.updated_at != .created_at), url: .html_url, body}'
```

The checks on a commit, the review's own among them:

```bash
gh api --paginate 'repos/OWNER/REPO/commits/COMMIT/check-runs?per_page=100' \
  --jq '.check_runs[] | "\(.name): \(.conclusion // .status) \(.html_url)"'
```

## Ask for a fresh review

If the review workflow can be started by hand for one PR, that's the best way, because it needs no push:

```bash
gh api repos/OWNER/REPO/actions/workflows/REVIEW_WORKFLOW.yml/dispatches \
  -f ref=main -f 'inputs[pr_number]=NUMBER'
```

`pr_number` is an example. Read the workflow for the name it uses. GitHub answers with nothing when it worked.

If the workflow listens for a mention instead:

```bash
gh api repos/OWNER/REPO/issues/NUMBER/comments -f body='@claude please review'
```
