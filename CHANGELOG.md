# Changelog

All notable changes to **Start Green Stay Green** are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Versions up to `1.0.0` were unreleased internal milestones; the
`1.0.0` line collects every roadmap phase that landed by May 2026.
`1.1.0` is the first published version.

## [Unreleased]

### Changed

- **The Ralph loop's skills all come from one pinned commit of their source now.**
  `scan-issue-writer` moves to its newest version: it works in cloud sessions that
  refuse some of `gh`'s commands, and keeps a security hole out of a public issue.
  `de-slopify` and `discord-ralph-recap` do the same as before.

### Fixed

- **The Dependabot bridge no longer fails on every pull request.** GitHub has
  blocked the `pull_request_target` event by default in public repositories since
  December 2, 2026. The bridge now runs daily instead, here and in projects made
  with `--with-ralph-loop`.

## [1.3.0] — 2026-12-28

### Added

- **A new project gets `clicklist`**, 9 skills in place of 8. When a setup needs
  your own account or hands, `/clicklist` makes one page with a checkbox and a
  tested link for every step, and answers the questions you write on it.
  [Installed skills](docs/INSTALLED_SKILLS.md) has the full list.

### Changed

- `address-feedback` says when a drain covers a pull request's merge: only when
  your own message names its issue or plainly includes it.

## [1.2.1] — 2026-12-27

### Changed

- **A new project gets `tracer-code` and `file-naming-conventions` again**, 8
  skills in place of 6. 1.2.0 left them out, but they hold ways of working that
  every project should start with (#744).
  [Installed skills](docs/INSTALLED_SKILLS.md) has the full list.

## [1.2.0] — 2026-12-27

### Added

- **New projects get `drain`.** It takes a set of issues from open to merged:
  as many at once as can't collide, one CI run for each pull request, a look at
  the running app before a visible change, and a merge once every gate passes
  (#741).

### Changed

- **A new project gets 6 skills in place of 24.** The five that stay hold this
  workflow's own rules, and they're shorter. The other 18 taught what a current
  model does unasked or what the project's checks already enforce.
  [Installed skills](docs/INSTALLED_SKILLS.md) says why each one went and how to
  add it back. A project that has them keeps them (#741).
- The Ralph loop's agents no longer call skills outside that set, and
  `--with-ralph-loop` brings `backlog-grooming` along (#741).

## [1.1.1] — 2026-12-26

### Added

- **One contract for every language.** `tests/language_contract/` checks that
  a new project in each of the ten languages has one check script, versions
  that stay put, an app folder of its own and jobs that end within 15 minutes.
  The First Run workflow also plants flaws in a new project of each language,
  one for each check, and fails when a check misses its flaw
  (Geoffe-Ga/app-goblin#215, #217, #219, #221, #223, #225, #227, #229 and #231).

- **New Rust projects stop at 10 paths through a function**, like the other
  nine languages. `lint.sh` runs Lizard after Clippy, so it's one more tool to
  install: `pipx install lizard==1.23.0` (#720).

### Changed

- **Mutation tests no longer run in CI.** They repeat the whole test suite for
  every small change they make, which costs more time and tokens than it gave
  back. New apps lose the weekly run, and the Ralph loop loses its
  twice-monthly Claude scan, here and in new apps. The `CLAUDE.md` of a new app
  has three gates instead of four, without the 80% mutation score for every
  pull request. `scripts/mutation.sh` stays, to run by hand on code where a
  small slip is costly. An app you already made keeps its files: delete
  `.github/workflows/mutation.yml`, or the `mutation` job in `ci.yml` for Go
  and Rust.

- **New apps get the newest skills.** The 24 skills that every app gets are now
  exact copies of one commit of well-worn-tools. `reference/skills.lock.json`
  records the commit and a fingerprint for every file, and a test fails when a
  copy differs. Fourteen of them were behind their source
  (Geoffe-Ga/app-goblin#188).

- **AI features use Claude Sonnet 5.6 by default.** Claude Sonnet 4.5, the
  default until now, was retired by Anthropic on November 30, 2026, so every
  AI step that didn't name another model failed. Sonnet 5.6 costs a third less
  per token. Model ids now live in one file,
  `start_green_stay_green/ai/models.py`. The `anthropic` extra needs SDK 0.47.0
  or later.

### Fixed

- **`green enhance` no longer charges for changes it throws away.** Without
  `--force` it paid for the AI calls, kept the existing files, said they were
  re-tuned and recorded them as done. Now it checks first. It keeps existing
  files, names them, points to `--force`, and tunes only the subagents whose
  file is missing. When everything exists it reads no API key and exits with
  code 1. The same goes for `--batch`, which also no longer fetches paid
  results that it couldn't save. If you ran `green enhance` without `--force`
  before, run it once with `--force` to get the tuned files (#654).

- **macOS no longer asks for the keychain when the key is already exported.**
  Start Green opened the keychain before it looked at `ANTHROPIC_API_KEY`,
  the reverse of what the docs promise. When it does need the keychain and
  macOS asks, the terminal now says why there can be two dialogs and that
  Always Allow ends them (#732).

- **AI features work with every current Claude model.** The newest models always
  think before they answer and can't be forced into a tool call, and `green`
  relied on the opposite. It now finds the answer wherever it is
  in the response, leaves room for the thinking, and asks again when a tool call
  is missing. An answer that was declined or cut off is an error and is no
  longer written to disk as if it were finished.

- **`green enhance --batch` sends ids that the API accepts.** They held a colon,
  which the Message Batches API doesn't allow. One unusable answer in a batch no
  longer discards the others.

- **A new Java project's linters say what's wrong.** `lint.sh` and the
  pre-commit hooks ran Checkstyle and PMD in Maven's quiet mode, which prints
  how many violations there are but not where. Now each one is listed with its
  file, line and rule (Geoffe-Ga/app-goblin#221).
- **`iteration-trigger.yml` reads the review's real verdict.** It used
  to search the whole review body for "CHANGES_REQUESTED" and then
  "LGTM", so a COMMENTS review that mentioned LGTM was announced as
  "cleared to squash merge", and an LGTM review that mentioned
  CHANGES_REQUESTED as needing changes. It now reads only the
  `## Verdict:` line, only from the accounts the review workflow posts
  as, never from its own summaries, and only when the review is newer
  than the head commit. A COMMENTS verdict is cleared only once its
  follow-ups are filed. `pr-ready.sh` likewise ignores the trigger's
  summary comments, which echo the verdict and could stand in for it (#626).
- **`run_async()` no longer leaks a coroutine.** Called while an event
  loop is running, it closes the coroutine before it raises (#502).

## [1.1.0] — 2026-12-25

The first version on PyPI: `pipx install start-green-stay-green`.
Each language under Added is described as it first landed. Where a
Changed entry says otherwise, it describes what 1.1.0 generates.

### Added

- **Swift (watchOS) language support** — `green init --language swift`
  generates an SPM package (watchOS app scaffold)
  with the full quality stack: swift-format + SwiftLint pre-commit hooks
  and scripts (complexity ≤10), XCTest with a ≥90% llvm-cov coverage
  gate, gitleaks/detect-secrets secret scanning, Periphery dead-code
  analysis, SwiftLint custom-rule architecture enforcement, and a
  macOS-runner CI pipeline. Foundation (#351), quality
  tooling (#352), CI pipeline (#353), tests (#354), documentation
  (#355). A real generated example lives in `examples/swift/`.

- **Kotlin (Wear OS) language support** — `green init --language kotlin`
  generates a Gradle (Kotlin DSL) Wear OS app scaffold (Galaxy Watch 4+ /
  Wear OS 3, Jetpack Compose for Wear OS, Kotlin 2.0 on JDK 17/21) with
  the full quality stack: ktlint + detekt pre-commit hooks and scripts
  (complexity ≤10), JUnit tests with a ≥90% Kover coverage gate,
  gitleaks/detect-secrets secret scanning, OWASP dependency-check CVE
  scanning, Konsist architecture enforcement, and an ubuntu-runner CI
  pipeline with a JDK 17/21 test matrix plus a Wear OS debug-APK build.
  Foundation (#356), quality tooling (#357), CI pipeline (#358), tests
  (#359), documentation (#360). A real generated example lives in
  `examples/kotlin/`.

- **C/C++ (Tizen native) language support** — `green init --language cpp`
  generates a Tizen native watch-app scaffold (Samsung Galaxy Watch,
  appcore `watch_app` lifecycle + EFL UI) with a deliberate two-build
  split: the pure-logic library and its Catch2 tests build with plain
  CMake ≥3.20 + Conan 2 (C++17 pinned) on any host, while `.tpk`
  packaging stays a local Tizen Studio CLI step. Full quality stack:
  clang-format + clang-tidy + cppcheck pre-commit hooks and scripts,
  lizard complexity gate (≤10), a ≥90% gcov/lcov coverage gate,
  gitleaks/detect-secrets secret scanning, flawfinder CWE-mapped
  dangerous-API scanning, a stdlib-Python include-boundary architecture
  checker, and an ubuntu-24.04 CI pipeline that runs the generated
  scripts themselves with a gcc/clang build-and-test matrix. Foundation
  (#361), quality tooling (#362), CI pipeline (#363), tests (#364),
  documentation (#365). A real generated example lives in
  `examples/cpp/`. Also fixed with #365: the generated Swift README now
  advertises its real CI pipeline (generated since #353) instead of
  listing CI/CD as planned.

- **Java (Wear OS legacy Android Wear) language support** —
  `green init --language java` generates a legacy Android Wear
  watch-app scaffold — the maintenance path for existing Java watch
  apps — with a deliberate two-build split: the pure-logic sources and
  their JUnit 4 tests build with plain Maven (Java 17) on any host,
  while the watch APK stays an Android-tooling (Android Studio /
  Gradle) build the generator does not scaffold. Full quality stack:
  google-java-format plus Checkstyle/PMD/SpotBugs pre-commit hooks as
  Maven goals, a PMD cyclomatic-complexity gate (≤10,
  `pmd-ruleset.xml`), a ≥90% JaCoCo line-coverage gate bound in
  `pom.xml`, gitleaks/detect-secrets secret scanning, OWASP
  dependency-check CVE scanning (NVD_API_KEY-gated), an ArchUnit
  architecture test, and an ubuntu CI pipeline with a JDK 17/21
  (Temurin) matrix running the same Maven goals as the local build.
  Foundation (#366), quality tooling (#367), tests (#368),
  documentation (#369). A real generated example lives in
  `examples/java/`.

- **C# (.NET) language support** — `green init --language csharp`
  generates a general .NET 8 scaffold (a console app plus xUnit tests
  compiling into one assembly) where every quality gate runs inside
  the dotnet CLI and the generated `.csproj` is the single source of
  the quality policy: Roslyn analyzers with warnings-as-errors in
  every build, dotnet format in check mode as a pre-commit hook, a
  CA1502 cyclomatic-complexity gate (≤10, bound in
  `CodeMetricsConfig.txt`), a ≥90% Coverlet line-coverage gate bound
  in the csproj, gitleaks/detect-secrets secret scanning, the
  SecurityCodeScan analyzer plus a `dotnet list package --vulnerable`
  CVE scan, a NetArchTest architecture test, and an ubuntu CI pipeline
  on the .NET 8 SDK running the same dotnet gates as the local build.
  Quality tooling on the foundation scaffold + CI (#370), tests
  (#371), documentation (#372). A real generated example lives in
  `examples/csharp/`.

- **Ruby language support** — `green init --language ruby` generates
  a plain-Ruby scaffold (a `lib/` module plus RSpec specs) where
  RuboCop is one tool wearing four hats — formatter (Layout cops),
  linter (Lint/Style), cyclomatic-complexity gate (≤10 via
  `Metrics/CyclomaticComplexity`), and source-level security (the
  Security cop department) — with the generated `.rubocop.yml` as the
  single home of that whole policy. The toolchain: a check-mode
  RuboCop pre-commit hook from the official rubocop/rubocop manifest
  (the upstream `--autocorrect` default overridden), RSpec with a
  ≥90% SimpleCov line-coverage gate bound in `spec/spec_helper.rb`
  and activated by `COVERAGE=true`, gitleaks/detect-secrets secret
  scanning, a bundler-audit dependency CVE scan (Brakeman is
  documented as the add-on for when Rails is adopted — it errors on
  plain-Ruby projects), parked Packwerk architecture-boundary
  templates, and an ubuntu CI pipeline with a Ruby 3.3/3.4 matrix
  running the same gates as the local build. Quality tooling on the
  foundation scaffold + CI (#373), tests (#374), documentation
  (#375). A real generated example lives in `examples/ruby/`.

- **`pipx install start-green-stay-green`** — the wheel now carries the
  reference files that `green init` copies, so it works with no checkout
  present. Before, an installed copy held only the Python modules, and
  `green init` could not find its templates. `start-green-stay-green` is
  also a command, so `uvx start-green-stay-green` works.
- **Release workflow** — publishing a GitHub release builds the package,
  verifies a pipx install, and publishes to PyPI with Trusted Publishing,
  so no token is stored.

- **A Python backend and a TypeScript frontend in one repository.**
  `green init -l python:backend -l typescript:frontend` puts a whole project
  in each folder. `./scripts/check-all.sh` at the top checks both and names
  the side that failed, and CI runs the sides at the same time. The first-run
  check covers it whenever it covers both languages
  (Geoffe-Ga/app-goblin#75).

### Changed

- **New Go, Rust and Swift projects are green on their first run.** CI
  runs the same two commands as a local run, `./scripts/check-all.sh`
  and `pre-commit run --all-files`, with the same pinned tools. Each
  gate checks without changing files, a missing tool fails with its
  install command instead of skipping, and tests must cover 90% of the
  project's own code. Go moves to 1.27.5 with golangci-lint 2.16.0,
  govulncheck and gremlins. Rust pins 1.101.0 with a committed
  `Cargo.lock`, cargo-llvm-cov, cargo-audit and cargo-mutants. Swift
  moves to tools version 6.0, builds for the watch, formats with the
  swift-format that ships with Xcode, and scans with OSV-Scanner.
  Go and Rust mutation testing runs weekly instead of on every push
  to `main`.

- The package is built with hatchling instead of setuptools, and its
  metadata links to this repository.
- Sphinx is no longer a development dependency. `scripts/docs.sh` uses
  pdoc, and Sphinx held docutils at a version with two known CVEs.

- **`address-feedback` turns on auto-merge once every gate passes.**
  After a current trusted `LGTM`, or a `COMMENTS` verdict with every
  finding filed as a P0–P3 follow-up issue, the skill hands the merge
  to GitHub with auto-merge (squash) while required checks are still
  running, and squash-merges directly when nothing is left to wait
  for. It turns auto-merge off before any further push, on a
  `CHANGES_REQUESTED` verdict, or when a hold label appears. Ported
  from `well-worn-tools` #24; applies to this repo's own
  `.claude/skills/` and to the copy `green init` generates from
  `reference/skills/`. The readiness-script gate now reads
  `pr-ready.sh`'s `pending` as agreement with auto-merge.
- **`pr-ready.sh` accepts a `COMMENTS` verdict once its follow-ups are
  filed.** A fresh `COMMENTS` verdict followed by `address-feedback`
  Step 1A's `Follow-ups filed:` comment now reports `ready` (or
  `behind`), like a fresh `LGTM`. A fresh `COMMENTS` verdict with no
  such comment reports the new `needs-followups` token, and
  `ralph-tick` runs Step 1A for it. Step 1A always posts that comment
  (`Follow-ups filed: none` when nothing was actionable). Applies to
  this repo and to the `--with-ralph-loop` templates.

- **Java, Kotlin, C# and C++ projects pass their own checks on the first
  run.** None of the four did before. CI now runs the same two commands
  as a developer, `./scripts/check-all.sh` and `pre-commit run
  --all-files`, and `check-all.sh` fails instead of passing when a tool
  is missing or the CVE scan cannot run.
  - All four: `format.sh` checks by default and writes with `--fix`, and
    tool versions are pinned and current.
  - Java: Spotless runs google-java-format from the pom. osv-scanner
    replaces OWASP dependency-check, which skipped itself without an NVD
    API key. CI runs JDK 21 and 25.
  - Kotlin: AGP 9, Kotlin 2.5 and JDK 21. Gradle downloads ktlint and
    detekt, the Gradle wrapper is optional, a Robolectric test starts
    the app, and osv-scanner replaces OWASP dependency-check.
  - C#: .NET 10, because .NET 8 no longer gets security fixes. The
    project now builds (it had two entry points) and measures coverage.
  - C++: gcovr replaces lcov, and osv-scanner checks the Conan packages.
  - Java and Kotlin package names drop separators
    (`com.example.wristtimer`, not `com.example.wrist_timer`), because
    both languages' style checks reject underscores there.
  - Java and Kotlin projects download from Google's copy of Maven Central
    first and from Central itself second. Central answers "429 Too Many
    Requests" to GitHub's shared runners, which could fail a first run.

- **A repository with a folder per language checks itself faster.**
  `./scripts/check-all.sh` runs the folders at the same time, shows each one's
  output in one piece and says how long it took. CI keeps the pre-commit tools
  between runs. The generated README says how long each job takes on GitHub's
  free machines, with the date it was measured (Geoffe-Ga/app-goblin#76).

### Fixed

- `green version` reads the package's version instead of its own copy,
  which a release could leave behind.
- Swift projects whose name starts with a digit or is a Swift keyword
  compile: the app and test types get an `App` prefix (#557, #643). Rust crate
  names get the same guard.
- Running `green init` in a Go, Rust or Swift project that has its own
  code no longer adds a starter test that checks the starter app.
- **A new Python app's checks read the app's own code.** The generated CI
  aimed Bandit, Xenon, Radon and Vulture at `src/`, which the generator
  doesn't create, and Bandit and Xenon pass when a folder is missing.
  They now name the package folder, and the generated `security.sh` and
  `complexity.sh` fail if that folder is gone (Geoffe-Ga/app-goblin#68).
- **A new Python app's CI runs `./scripts/check-all.sh`,** the script a
  person runs, instead of its own list of tools. Pylint and Vulture moved
  into `lint.sh`, and both are now installed. The step that imported
  `start_green_stay_green`, and the Codecov upload that needed a token,
  are gone (Geoffe-Ga/app-goblin#69).
- **A new Python app builds, and passes its own hooks and audit.** The
  build names the package instead of guessing, the commit hooks match the
  tools the app installs and run on any supported Python, and
  `requirements-dev.txt` replaces the vulnerable pip and setuptools that
  a new environment starts with. The generated CLAUDE.md and its docs
  have no unfilled `{{...}}` left, for any language
  (Geoffe-Ga/app-goblin#70).
- **A new Python app's mutation score is real.** `mutation.sh` looked for
  totals that mutmut 2 doesn't print, and passed when it found none. It
  now counts them in mutmut's cache, and fails when nothing ran. Mutation
  tests moved from every push on `main` to a weekly workflow that can
  also be started by hand (Geoffe-Ga/app-goblin#71).
- **New Python, TypeScript and Ruby projects are green on their first
  run.** Each ships a lockfile, exact tool versions without known
  vulnerabilities, and a `.gitignore`. CI runs `check-all.sh` and
  `pre-commit`, the same two commands you run, and the commit hooks call
  the project's own scripts, so every place uses one version of a tool.
  TypeScript's mutation tests moved to a weekly workflow, like Python's.
- **Project names such as `3dprinter` or `class`** now give a package
  name that Python and Swift accept, and a two-language project's setup
  steps name the scripts that exist.
- **A new project's review bot reviews the right pull request.** The
  workflow never said which one to read, so with several open the bot
  could review and comment on another. It now gives the number (#708).
- **A project with several languages gets CI for all of them.** Only the
  first language used to be checked. `ci.yml` now has a job for each
  language's `check-all.sh` and one job that runs every hook (#706).
  When a Swift project also has Java or Kotlin, its Mac job takes a pinned
  Microsoft JDK and refuses one whose signature doesn't check out.

- **Every command in a new TypeScript project's README works.** `npm start`,
  `npm run lint:fix` and `npm run test:watch` were named there but missing
  from `package.json`. The README now also starts with
  `./scripts/check-all.sh`, the one command CI runs
  (Geoffe-Ga/app-goblin#74).
- **No project claims a license it has no file for.** Every generated
  README, and the Python, TypeScript and Rust manifests, said MIT with no
  LICENSE file. Now `green init --license mit` or `apache-2.0` writes the
  file and names it everywhere, and without a choice the README says there
  is no license yet (Geoffe-Ga/app-goblin#72).

### Internal

- **`scripts/first_run.py`** generates a project, makes its first commit
  and runs every step of the CI workflow the project ships with.
  `.github/workflows/first-run.yml` does the same on GitHub's own runners
  for every supported language and four two-language projects, on each
  pull request that can change a generated project and once a week.

- **The first-run check covers every script in a new Python project.** It
  also runs the ones CI never calls: `fix-all.sh`, `coverage.sh`,
  `mutation.sh`, `analyze_mutations.py` and `pr-status.sh`
  (Geoffe-Ga/app-goblin#73).

## 1.0.0 — 2026-05-10

An internal milestone, never tagged or published. Bundles the
entire claude-init optimization roadmap (Phases 0 → 5b).

### Added

- **`green enhance` command** (Phase 3b, [#309]) — re-run Pass 2 (AI
  tuning) over an existing `green init` project without
  re-scaffolding. Useful after `--offline` initial runs or after
  reference subagents change in this repo.
- **`green enhance --batch` and `--wait` flags** (Phase 5b, [#315]) —
  submit subagent tunings via the Anthropic Message Batches API for
  a 50 % cost discount at the price of a ≤24 h SLA. Two-call submit-
  then-resume by default; `--wait` blocks in-process. See
  [`plans/architecture/ADR-001-batch-enhance.md`](plans/architecture/ADR-001-batch-enhance.md).
- **`green init --offline` and `--no-enhance` flags** (Phase 3a,
  [#308]) — split init into a deterministic Pass 1 scaffold + an
  optional Pass 2 polish so users without an API key (or who don't
  want the polish today) get a complete project in ~3 s.
- **`.claude/.enhance-state.json` resume cursor** (Phase 3c, [#310])
  — `green enhance` skips targets whose source content hasn't
  changed since the last successful run; `--force` overrides.
- **Anthropic Message Batches API primitives** (Phase 5a, [#313]):
  `submit_tool_use_batch`, `poll_batch`, `fetch_batch_results` on
  `AIOrchestrator`; `BatchProgress` state extension; new
  `start_green_stay_green/ai/types.py` shared types module breaking
  the orchestrator ↔ batch import cycle.
- **6-component prompt templates** (Phase 4, [#312]) — every
  generator prompt hoisted into Jinja2 templates under
  `start_green_stay_green/ai/prompts/templates/`, each conforming to
  the Role / Goal / Context / Format / Examples / Constraints
  framework.
- **Prompt caching + `tool_use` structured output** (Phase 2c,
  [#311]) — system blocks now carry `cache_control` markers so
  identical prefixes hit Anthropic's cache; tuning results return
  via the `report_tuning` tool schema instead of free-text JSON.
- **Language-specific setup instructions** in `green init` output
  (#279).
- **`await-claude-review`, `address-feedback`, and Phase-5 skills**
  imported from `well-worn-tools` ([#303], [#314]).

### Changed

- **Default `green init` is two-pass** (Phase 3a, [#308]). Pass 1
  (deterministic scaffold) writes a complete project in ~3 s; Pass 2
  (AI polish) runs in parallel afterwards. Fall back to Pass 1 only
  with `--offline` or `--no-enhance`.
- **AI-orchestrated generation runs in parallel** (Phase 2, [#305])
  — `asyncio.gather` over the per-target tunings instead of
  sequential awaits. ~3× speedup on the AI-bound segment.
- **Generator prompts share a cache prefix** (Phase 2c, [#311]). The
  system blocks for `claude_md_tune`, `ci_enhance`, and
  `content_tune` are byte-identical across runs so Anthropic's
  prompt cache hits; observed ~80 % cache-hit rate on the second
  invocation in a row.
- **`green init`'s "Skipped (no API key)" steps removed** (Phase 3a,
  [#308]) — the new two-pass model means Pass 1 always succeeds and
  Pass 2 is gated explicitly by `--offline` / `--no-enhance` /
  presence of `ANTHROPIC_API_KEY`. Behavior change worth calling
  out: a user without a key now sees a complete (Pass-1-only)
  project rather than a partially-scaffolded one with explicit
  skips.

### Deprecated

- **`green init --api-key VALUE`** (since #308). The flag still
  works but is hidden from `--help` because passing secrets via
  argv leaks them into shell history and `ps` listings. Use
  `ANTHROPIC_API_KEY` in the environment or the system keyring
  (prompted automatically) instead. Removal is targeted for the
  next minor release.

### Fixed

- TypeScript projects with Prettier no longer fail their own quality
  gates (#287).
- Pre-commit version drift on Black (#289).
- Dependency upgrades for `pyupgrade` / `refurb` Python 3.14 compat
  (#290).
- Language deduplication in `_get_setup_instructions` (#288).
- Dependabot allowed in `claude-review` workflow (#278).

### Performance

- **`green init --offline`**: ~3 s wall clock, 0 API calls.
- **`green init` (default, two-pass)**: ~6–10 s wall clock, ≤3 API
  calls (one per Pass-2 target). Down from ~25–40 s pre-Phase-2.
- **`green enhance`**: ~3–6 s wall clock, ≤3 API calls.
- **`green enhance --batch`**: minutes – hours wall clock (gated by
  the Anthropic SLA), ≤3 API calls, 50 % cost vs sync.

Numbers are rough order-of-magnitude on a Mac M-series with the
default model; see `plans/2026-05-03-claude-init-optimization-roadmap.md`
for the methodology.

### Tests + quality

- **1783 unit + integration/e2e tests** (was ~1700 pre-roadmap).
- **Coverage 92.92 %** (threshold 90 %).
- All five CI gate scripts (lint, format, typecheck, security,
  complexity) pass; every function grade A under xenon.

[#303]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/303
[#308]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/308
[#309]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/309
[#310]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/310
[#311]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/311
[#312]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/312
[#313]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/313
[#314]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/314
[#315]: https://github.com/Geoffe-Ga/start_green_stay_green/pull/315
[Unreleased]: https://github.com/Geoffe-Ga/start_green_stay_green/compare/v1.3.0...HEAD
[1.3.0]: https://github.com/Geoffe-Ga/start_green_stay_green/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/Geoffe-Ga/start_green_stay_green/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/Geoffe-Ga/start_green_stay_green/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/Geoffe-Ga/start_green_stay_green/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/Geoffe-Ga/start_green_stay_green/releases/tag/v1.1.0
