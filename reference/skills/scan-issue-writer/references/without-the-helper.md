# The same steps without the helper

Use these where App Goblin's helper isn't installed. They need GitHub's own command line tool, `gh`, signed in. Every one goes through `gh api`, so they also work in cloud sessions that refuse the tool's other commands.

If a command fails, pass on its reason and stop. A list you couldn't read isn't an empty one.

## Step 4: Look for the finding, and update it

```bash
gh api --paginate 'repos/OWNER/REPO/issues?state=open&per_page=100' \
  --jq '.[] | select(.pull_request | not) | "#\(.number) \(.title)"'
gh api repos/OWNER/REPO/issues/NUMBER/comments -F body=@FILE --jq .html_url
gh api -X PATCH repos/OWNER/REPO/issues/NUMBER -F body=@FILE --jq .html_url
```

`-F body=@FILE` reads the text from a file. `-f` would send the file's name instead.

## Step 5: Create a missing label, and the issue

```bash
gh api --paginate 'repos/OWNER/REPO/labels?per_page=100' --jq '.[].name'
gh api repos/OWNER/REPO/labels -f name="scan:<name>" -f color=c5def5 \
  -f description="Filed by the <name> maintenance scan"
gh api repos/OWNER/REPO/issues -f title="[scan:<name>] <specific finding>" \
  -F body=@/tmp/scan-issue.md \
  -f 'labels[]=<priority>' -f 'labels[]=scan:<name>' -f 'labels[]=agent-ready' \
  --jq '.number, .html_url'
```

Create only the labels that the first command doesn't list.
