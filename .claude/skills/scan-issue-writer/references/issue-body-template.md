# The six parts of a scan issue

When the repo has `prompts/templates/scan-issue-body.md`, that file is the one
to fill in. It wins over this page, so don't copy it here.

When it doesn't, write these six as headings, in this order. The issue is a
prompt: an agent picks it up and works from nothing else.

| Part | What it holds |
|---|---|
| **Role** | Who does the work, and the repo's own rules they follow |
| **Goal** | One sentence that a test can prove |
| **Context** | `file:line` at the scanned commit, that commit, and the tool's own output as proof |
| **Output Format** | One pull request with a failing test first, the repo's check script green, and `Closes #N` |
| **Examples** | One short before and after, 5 to 15 lines |
| **Constraints** | What mustn't change, no silenced warnings, this issue only, and "close it with a comment if it no longer happens" |

An issue that's missing one gets `needs-spec` and not `agent-ready`.
