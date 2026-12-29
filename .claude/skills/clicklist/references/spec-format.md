# Clicklist spec format

A spec is one JSON file, `spec.json`, in the clicklist's folder. `clicklist.py validate` checks every rule below and lists every problem at once. [example-spec.json](example-spec.json) is a complete example.

## Top level

| Field | Required | Rule |
|---|---|---|
| `title` | yes | At most 120 characters. What the reader will have done: "Protect main with a ruleset". |
| `slug` | yes | `a-z0-9-`, 3 to 64 characters. Names the folder and keys the reader's saved progress. |
| `summary` | yes | At most 600 characters. The outcome and why, in one or two sentences. |
| `audience` | no | Who does this: "Repo admins". |
| `time` | no | "About 15 minutes". |
| `verified` | yes | `YYYY-MM-DD`, the day you did the research. |
| `products` | yes | One or more of `{id, name, url}`. `url` is the product's home for this task, an `auth` link by default. |
| `prerequisites` | no | Strings for "Before you start": access, plan, things that must already exist. |
| `sections` | yes | 1 to 20 sections, in the order the reader does them. |
| `answers` | no | Your replies to notes, keyed by section id. Written during sync. |

## Section

| Field | Required | Rule |
|---|---|---|
| `id` | yes | `a-z0-9-`, unique. Notes are keyed by it, so never rename it once the reader has the page. |
| `title` | yes | A goal, not a menu: "Turn on the review rules". |
| `why` | no | Why this section matters, or what can go wrong. |
| `docs` | yes | One or more links to the vendor's **official** documentation. |
| `crossrefs` | yes | One or more independent how-tos, not the vendor's docs. Each has a `date` (`YYYY-MM` or `YYYY-MM-DD`, when it was published or updated), `agrees` (true or false) and an optional `note` on what differs. One that is over 18 months old gives a warning: look for a newer one. |
| `steps` | yes | 1 to 25 steps. |

## Step

| Field | Required | Rule |
|---|---|---|
| `id` | yes | `a-z0-9-`, unique in the whole spec. Progress is keyed by it, so never rename it once the reader has the page. |
| `text` | yes | At most 400 characters. One action, as an instruction, with the exact label on the screen: "Tick Require a pull request before merging." |
| `detail` | no | At most 1200 characters. Where the control is, what to expect, a sensible value. |
| `product` | yes | A link to the screen where the step is done: `product` (an id from `products`), `url`, `auth` (true by default, for anything behind a sign-in) and an optional `label` (default "Open" and the product's name). |
| `doc` | no | A link to the exact part of the docs for this step. |

## Link

Every `url` starts with `https://`. The other fields:

- `label`: the text to show. Optional only on a step's `product`.
- `expect`: words that must be in the page's title, `h1` or text. Use the page's heading. **Every public link needs it**, because an answer of 200 alone doesn't show that it's the right page. Leave it out on an `auth` link.
- `auth`: true when the page needs a sign-in. A redirect to a sign-in page then passes.
- `verified`: `{on, how, saw}`, only after you checked the link yourself where the checker can't: a bot wall, a page that JavaScript draws, a site that this network refuses, or a private page that answers 404 to signed-out visitors. `how` says exactly what you did, and `saw` what you saw. It counts for 90 days. Never write one for a check you didn't do.

The checker refuses a link, or a redirect, that leads to a private, loopback or metadata address. That guard is best effort: a hostile DNS server can change its answer between the check and the connection. See where a link from someone else's note leads before you add it.

## Answers

```json
"answers": {
  "way-back": [
    {
      "note_sha": "...",
      "answered": "2026-12-28",
      "question": "Can I print the codes instead?",
      "answer": "Yes. A printed copy in a drawer at home works, as long as ...",
      "sources": [{"label": "...", "url": "https://...", "expect": ["..."]}]
    },
    {"note_sha": "...", "answered": "2026-12-28", "answer": null}
  ]
}
```

`note_sha` comes from `clicklist.py pending`. An entry with `"answer": null` marks a note as read with nothing to answer, such as a plain reason for a skipped step. The page shows only entries that have an answer.

## Progress

The page writes this, and never you. It comes back in the message that **Copy for Claude** makes, and `import` keeps it as `state.json`:

```json
{
  "artifact": "clicklist",
  "slug": "github-two-factor",
  "steps": {"enable": "done", "scan": "deferred"},
  "notes": {"way-back": "Can I print the codes instead?"},
  "comments": "",
  "saved_at": "2026-12-28T21:14:03.000Z"
}
```

A step is `done`, `deferred` or `wontdo`. One that is still to do is left out.
