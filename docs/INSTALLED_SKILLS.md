# Which skills a new app gets

`green init` installs nine. Until 1.1.1 it installed 24, and 1.2.0 installed six.

| Skill | What it holds that a model can't know |
|---|---|
| `drain` | How this workflow builds and merges many issues at once, and what waits for the person |
| `stay-green` | The four gates, and running each check once |
| `max-quality-no-shortcuts` | What counts as a bypass here, and what a rare exception has to carry |
| `ci-debugging` | How to read GitHub's logs where its command line tool is refused, and what "pre-existing" needs as proof |
| `await-claude-review` | Who may post a verdict, and how it arrives without polling |
| `address-feedback` | What each verdict leads to, and the merge gate |
| `tracer-code` | How the owner starts a big piece of work: every layer wired end to end with stubs first, then real logic one stub at a time |
| `file-naming-conventions` | How dated documents are named, so that they sort by date |
| `clicklist` | How the owner wants the steps that only a person can do: one page with a checkbox and a tested link for each, and notes that Claude answers |

With `--with-ralph-loop` you also get the four that the loop's own workflows call: `backlog-grooming`, `scan-issue-writer`, `de-slopify` and `discord-ralph-recap`.

## Why so few

Claude reads the description of every installed skill in every session, and a skill that it opens steers it. That pays off only when the skill says something that the model wouldn't do by itself. Most of the 24 were written for weaker models.

On December 27, 2026, a current model did five small jobs with none of these skills loaded:

| Job | What came back |
|---|---|
| Write tests for a pricing module | They caught 20 of 20 faults planted afterwards |
| Fix a paging bug where the lint check also failed | Fixed at the cause with a regression test, and no `noqa` |
| Get a failing `pip-audit` to pass | Upgraded to fixed versions, and ignored nothing |
| Build a small public web service with sign-in and uploads | Hashed passwords, safe queries, no shell, limits on size, time and parallel work |
| Build a booking page | Labels, focus styles and a clear way on from each error. No dark mode and no reduced motion |

It's one run of each, in a session that also knew the owner's rules for five repos, so it's a strong hint and not proof. What did go missing was type hints and docstrings where no check asked for them. In a new Python app MyPy refuses a function without type hints, and Pylint marks missing docstrings down, so they need no skill. `drain` asks for dark mode and reduced motion.

## What went, and why

| Skill | Why |
|---|---|
| `testing` | Done unasked, see above. Coverage is checked |
| `mutation-testing` | Done unasked, see above. `scripts/mutation.sh` is still there to run by hand |
| `bug-squashing-methodology` | Done unasked, see above. Its written analysis for every bug slowed small fixes |
| `security` | Done unasked, see above. The security scan is checked |
| `cve-remediation` | Done unasked, see above. Its one rule moved to `max-quality-no-shortcuts` |
| `concurrency` | Done unasked, see above |
| `error-handling` | Done unasked, see above. The linter refuses a bare `except` |
| `user-facing-error-messages` | Done unasked, see above |
| `frontend-aesthetics` | Mostly done unasked. It also pushed one CSS library. The parts that went missing are in `drain` |
| `vibe` | The formatter and the linter settle style |
| `documentation` | The docstring check settles it |
| `git-workflow` | The commit hook and `CLAUDE.md` hold the format. The rest is common knowledge |
| `comprehensive-pr-review` | The review workflow carries its own instructions |
| `architectural-decisions` | A model lays out options when it's asked to |
| `prompt-engineering` | Written for models that needed a fixed form |
| `skill-craft` | About writing skills, which most apps never do |

"Done unasked" was tried. The last five rows, `vibe` and `documentation` are a judgment from reading them.

1.2.0 also left out `tracer-code` and `file-naming-conventions`, on the same kind of judgment. 1.2.1 brought both back, because the owner wants every project to work that way. A model can do either when it's asked, but it can't know that it should.

`clicklist` was added after 1.2.1 for the same reason. It's also the first one here that brings a script. The script needs only `python3`, and runs only when Claude makes or updates such a page.

## Get one back

They all still exist in [well-worn-tools](https://github.com/Geoffe-Ga/well-worn-tools/tree/main/.claude/skills). Copy the folder into your app's `.claude/skills/`. An app that already has them keeps them: `green init` deletes nothing.

## Before one is added

Give a current model a real job without the skill. If it already does what the skill says, leave the skill out. If a check can hold the rule, write the check. A way of working that the owner wants in every project is reason enough.
