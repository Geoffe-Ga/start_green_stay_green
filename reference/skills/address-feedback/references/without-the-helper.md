# The same steps without the helper

Use these where App Goblin's helper isn't installed. They need GitHub's own command line tool, `gh`, signed in. Every one goes through `gh api`, so they also work in cloud sessions that refuse the tool's other commands.

If a command fails, pass on its reason and stop. Comments you couldn't read aren't "no comments", and checks you couldn't read aren't green.

If the session has GitHub's own MCP tools (`mcp__github__…`), those are fine too.

## Step 1: Read the PR and its comments

```bash
gh api repos/OWNER/REPO/pulls/NUMBER \
  --jq '{commit: .head.sha, branch: .head.ref, draft, mergeable, mergeable_state, labels: [.labels[].name], auto_merge: (.auto_merge != null)}'
gh api --paginate 'repos/OWNER/REPO/issues/NUMBER/comments?per_page=100' \
  --jq '.[] | {author: .user.login, at: .created_at, edited: (.updated_at != .created_at), url: .html_url, body}'
```

## Step 1A: File an issue

```bash
gh api --paginate 'repos/OWNER/REPO/issues?state=all&per_page=100' \
  --jq '.[] | select(.pull_request | not) | "#\(.number) \(.state) \(.title)"'
gh api repos/OWNER/REPO/issues -f title="TITLE" -F body=@FILE \
  -f 'labels[]=P3' -f 'labels[]=tech-debt' --jq '.number, .html_url'
```

`-F body=@FILE` reads the text from a file. `-f` would send the file's name instead.

## Steps 2 and 4: Read and answer the threads

Each thread starts with a comment that answers nothing, and the replies name it:

```bash
gh api --paginate 'repos/OWNER/REPO/pulls/NUMBER/comments?per_page=100' \
  --jq '.[] | {id, answers: .in_reply_to_id, author: .user.login, file: .path, line, body}'
gh api repos/OWNER/REPO/pulls/NUMBER/comments/THREAD/replies -F body=@FILE --jq .html_url
gh api repos/OWNER/REPO/issues/NUMBER/comments -F body=@FILE --jq .html_url
```

A thread waits for an answer when its last word is the reviewer's. In a Claude Code cloud session, `gh api -X POST repos/OWNER/REPO/pulls/NUMBER/ccr/comments/THREAD/resolve` also marks it as resolved. That address belongs to the session and not to GitHub, so elsewhere the user presses **Resolve conversation**.

## Step 6: Read the checks

```bash
gh api --paginate 'repos/OWNER/REPO/commits/COMMIT/check-runs?per_page=100' \
  --jq '.check_runs[] | "\(.name): \(.conclusion // .status)"'
gh api --paginate 'repos/OWNER/REPO/commits/COMMIT/statuses?per_page=100' \
  --jq '.[] | "\(.context): \(.state)"'
```

In the second list the newest comes first, and only the newest of each name counts. `success`, `skipped` and `neutral` are fine as long as something succeeded. Anything else isn't.

## Step 7: Merge

Once every gate holds, go by `mergeable_state`. Read it again first.

| `mergeable_state` | What to do |
|---|---|
| `clean` or `behind` | Nothing is left to wait for. Merge the exact commit. |
| `blocked` | GitHub waits for a required check or an approval. If a check has failed, stop. If they're still running, wait for them and read this again, or turn on auto-merge where the next part allows it. |
| `unstable` | Every required check passed, and another is running or has failed. Wait for a running one. A failed one doesn't block: merge the exact commit, and name the check in your report. |

Merge the exact commit. GitHub refuses if the branch has moved on:

```bash
gh api -X PUT repos/OWNER/REPO/pulls/NUMBER/merge -f merge_method=squash -f sha=COMMIT
```

**Auto-merge takes whatever the branch holds by then**, so a late push can slip in behind the review. Turn it on only where GitHub itself holds a new push back: the main branch requires a check that runs the review again and fails without a good verdict, or it requires an approval that a new push takes away. If you can't see that it does, wait for the checks and merge the exact commit.

Turn it on with the first of these that works:

1. The tool `mcp__github__enable_pr_auto_merge`, with `mergeMethod: "SQUASH"`.
2. In a Claude Code cloud session: `gh api -X PUT repos/OWNER/REPO/pulls/NUMBER/ccr/auto_merge -f merge_method=squash`. This address belongs to the session too.
3. In a session on the user's own computer: the merge command of the `gh` tool for pull requests, with `--auto --squash`. Only while the state is `blocked`, because on a clean PR it merges at once.

Then read the PR again and check that `auto_merge` is `true`, or that it has merged. Say that auto-merge is on and what GitHub still waits for. Say "merged" only once it has.

If the repo doesn't allow auto-merge, tell the user and leave the setting alone. Wait for the checks, and merge the exact commit.

**Auto-merge mustn't outlive the gates.** It stays on through later pushes, and it doesn't read labels. Turn it off before any further push, when a `CHANGES_REQUESTED` arrives, or when a hold label appears. Turn it on again only after every gate holds for the new commit. The way off is the way on:

1. `mcp__github__disable_pr_auto_merge`
2. `gh api -X DELETE repos/OWNER/REPO/pulls/NUMBER/ccr/auto_merge`
3. The same merge command as above, with `--disable-auto`
