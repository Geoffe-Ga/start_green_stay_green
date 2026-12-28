<!-- Made by scripts/language_table.py. Change the templates, not this page. -->

# What each language checks

Every new project gets one command, `./scripts/check-all.sh`, and its CI runs
that same command. This is what the command runs, read from a freshly
generated project of each language. Tests fail below 90% line coverage.

| Language | Format | Lint and types | Tests with coverage | Build | Security | Secrets | Complexity limit | Last proven |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Python** | isort, Black | Ruff, Pylint, Vulture, mypy, Radon, Xenon | pytest | build | Bandit, pip-audit | detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **TypeScript** | Prettier | ESLint, tsc | Jest | tsc | npm audit | detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Go** | gofmt, goimports | golangci-lint | go test -race | go build | govulncheck | detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Rust** | rustfmt | Clippy, Lizard | cargo llvm-cov | cargo build | cargo-audit | detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Java** | google-java-format | Checkstyle, PMD | JUnit, JaCoCo | — | SpotBugs, OSV-Scanner | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **C#** | dotnet format | Roslyn analyzers | xUnit, Coverlet | — | dotnet list package | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Ruby** | RuboCop | RuboCop | RSpec, SimpleCov | — | bundler-audit | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Swift** | swift-format | SwiftLint | XCTest, llvm-cov | xcodebuild | Periphery, OSV-Scanner | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **Kotlin** | ktlint | detekt | JUnit, Robolectric, Kover | — | OSV-Scanner | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |
| **C/C++** | clang-format | clang-tidy, cppcheck, Lizard | Catch2, gcovr | — | Flawfinder, OSV-Scanner | gitleaks, detect-secrets | 10 | [2026-12-28](https://github.com/Geoffe-Ga/start_green_stay_green/actions/runs/52344776573) |

**Complexity limit** is the most paths a function may have through it. A dash
means that nothing checks it. A dash under **Build** means there's no separate
step: C#, Java, Kotlin and C/C++ compile as part of their tests, and Ruby has
nothing to build. The tools under **Secrets** run as pre-commit hooks, which CI
runs too.

**Last proven** is the last weekly run in which a brand new project in that
language passed all of its checks on GitHub's machines. An older date than the
others means it hasn't passed since. **Unproven** means no weekly run has
passed yet. The [weekly runs][runs] are public.

The [CLI reference](CLI_REFERENCE.md#--language---l-text-optional) says what
to install for each language.

[runs]: https://github.com/Geoffe-Ga/start_green_stay_green/actions/workflows/first-run.yml?query=event%3Aschedule
