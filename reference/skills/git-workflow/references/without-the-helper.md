# The same steps without the helper

Use these where App Goblin's helper isn't installed. They need GitHub's own command line tool, `gh`, signed in. Every one goes through `gh api`, so they also work in cloud sessions that refuse the tool's other commands.

If a command fails, pass on its reason and stop. A list you couldn't read isn't an empty one.

## Step 1: Check for an existing issue

```bash
gh api --paginate 'repos/OWNER/REPO/issues?state=all&per_page=100' \
  --jq '.[] | select(.pull_request | not) | "#\(.number) \(.state) \(.title) \([.labels[].name])"'
```

GitHub lists pull requests as issues too, so the filter drops them.

## Step 2: Create a missing label

```bash
gh api --paginate 'repos/OWNER/REPO/labels?per_page=100' --jq '.[].name'
gh api repos/OWNER/REPO/labels \
  -f name="label-name" -f description="What it covers" -f color=0e8a16
```

## Step 3: Create the issue

```bash
gh api repos/OWNER/REPO/issues \
  -f title="type(scope): Brief description" \
  -F body=@plans/github-issues/ISSUE_slug.md \
  -f 'labels[]=label1' -f 'labels[]=label2' \
  --jq '.number, .html_url'
```

`-F body=@FILE` reads the text from a file. `-f` would send the file's name instead.

## Step 6: Open the PR

```bash
git push -u origin type/short-description-NNN
gh api repos/OWNER/REPO/pulls \
  -f title="type(scope): Brief description" \
  -F body=@plans/github-issues/PR_NNN_slug.md \
  -f head=type/short-description-NNN -f base=main \
  --jq '.number, .html_url'
```

If the repo's main branch has another name, use that as the `base`. GitHub refuses a second PR for the same branch, and says so.

## Step 7: Check that the issue closed

```bash
gh api repos/OWNER/REPO/issues/NNN --jq .state
```
