"""README generator.

Generates README.md file for target projects with project description,
installation instructions, usage guide, and quality tools documentation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from typing import TYPE_CHECKING

from start_green_stay_green.generators.base import BaseGenerator
from start_green_stay_green.generators.base import GenerationError
from start_green_stay_green.generators.base import validate_language
from start_green_stay_green.utils.cpp import CATCH2_VERSION
from start_green_stay_green.utils.cpp import CMAKE_MINIMUM_VERSION
from start_green_stay_green.utils.cpp import CPP_STANDARD
from start_green_stay_green.utils.cpp import cpp_identifier
from start_green_stay_green.utils.cpp import tizen_app_id
from start_green_stay_green.utils.csharp import DOTNET_VERSION
from start_green_stay_green.utils.java import ANDROIDX_WEAR_VERSION
from start_green_stay_green.utils.java import JAVA_BUILD_JDK
from start_green_stay_green.utils.java import JAVA_RELEASE
from start_green_stay_green.utils.java import android_package
from start_green_stay_green.utils.java import android_package_path
from start_green_stay_green.utils.kotlin import GRADLE_WRAPPER_VERSION
from start_green_stay_green.utils.kotlin import KOTLIN_BUILD_JDK
from start_green_stay_green.utils.licensing import NO_LICENSE
from start_green_stay_green.utils.licensing import ProjectLicense
from start_green_stay_green.utils.rust import CARGO_AUDIT_VERSION
from start_green_stay_green.utils.rust import CARGO_LLVM_COV_VERSION
from start_green_stay_green.utils.rust import LIZARD_VERSION
from start_green_stay_green.utils.swift import swift_module_name
from start_green_stay_green.utils.swift import swift_type_name

if TYPE_CHECKING:
    from start_green_stay_green.utils.file_writer import FileWriter


@dataclass(frozen=True)
class ReadmeConfig:
    """Configuration for README generation.

    Attributes:
        project_name: Name of the project (e.g., "my-project")
        language: Programming language (python, typescript, go, rust, etc.)
        package_name: Name of the main package/module (e.g., "my_project")
        project_license: The license the README names, or none
    """

    project_name: str
    language: str
    package_name: str
    project_license: ProjectLicense = NO_LICENSE

    def __post_init__(self) -> None:
        """Validate configuration after initialization.

        Raises:
            ValueError: If any required field is empty
        """
        if not self.project_name:
            msg = "Project name cannot be empty"
            raise ValueError(msg)
        if not self.language:
            msg = "Language cannot be empty"
            raise ValueError(msg)
        if not self.package_name:
            msg = "Package name cannot be empty"
            raise ValueError(msg)


class ReadmeGenerator(BaseGenerator):
    """Generate README.md for target projects.

    This generator creates a comprehensive README.md file with project
    description, installation instructions, usage guide, and documentation
    for the quality tools included in the project.

    All 10 supported languages (python, typescript, go, rust, java, csharp,
    ruby, swift, kotlin, cpp) are available at the generator level, and all
    of them run the full CLI pipeline (``sgsg init``): Kotlin graduated
    with #357/#358, C/C++ with #362/#363, Java with #366/#367, C# with
    #370, and Ruby with #373.

    Attributes:
        output_dir: Directory where README.md will be created
        config: Configuration for README generation
    """

    def __init__(
        self,
        output_dir: Path,
        config: ReadmeConfig,
        *,
        file_writer: FileWriter | None = None,
    ) -> None:
        """Initialize the README Generator.

        Args:
            output_dir: Directory where README.md will be created
            config: ReadmeConfig with project settings
            file_writer: Optional FileWriter for additive behavior.
                If provided, existing files are skipped instead of overwritten.

        Raises:
            ValueError: If output_dir is invalid or language is unsupported
        """
        self.output_dir = Path(output_dir)
        self.config = config
        self._file_writer = file_writer
        self._validate_config()

    def _validate_config(self) -> None:
        """Validate configuration and ensure output directory exists.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.config.language:
            msg = "Language cannot be empty"
            raise ValueError(msg)

        if not self.config.package_name:
            msg = "Package name cannot be empty"
            raise ValueError(msg)

        if not self.config.project_name:
            msg = "Project name cannot be empty"
            raise ValueError(msg)

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def _write_readme(self, readme_path: Path, content: str) -> Path:
        """Write README.md to disk.

        If a FileWriter is configured, delegates to it for existence checking.
        Otherwise, writes directly (original behavior).

        Args:
            readme_path: Path where README.md will be written.
            content: README content to write.

        Returns:
            Path to the written README.md.

        Raises:
            GenerationError: If file cannot be written.
        """
        if self._file_writer is not None:
            self._file_writer.write_file(readme_path, content)
            return readme_path

        try:
            readme_path.write_text(content, encoding="utf-8")
        except OSError as e:
            msg = f"Failed to write README.md: {e}"
            raise GenerationError(msg, cause=e) from e
        return readme_path

    def generate(self) -> dict[str, Any]:
        """Generate README.md.

        Returns:
            Dictionary mapping file name to generated file path

        Raises:
            GenerationError: If generation fails
            ValueError: If configuration is invalid
        """
        validate_language(self.config.language)

        # Dispatch to language-specific generator
        generators = {
            "python": self._generate_python_readme,
            "typescript": self._generate_typescript_readme,
            "go": self._generate_go_readme,
            "rust": self._generate_rust_readme,
            "java": self._generate_java_readme,
            "csharp": self._generate_csharp_readme,
            "ruby": self._generate_ruby_readme,
            "swift": self._generate_swift_readme,
            "kotlin": self._generate_kotlin_readme,
            "cpp": self._generate_cpp_readme,
        }
        return {"README.md": generators[self.config.language]()}

    def _generate_python_readme(self) -> Path:
        """Generate Python README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._python_readme_content())

    def _python_readme_content(self) -> str:
        """Generate Python README.md content.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Python project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one, including:

- ✅ Comprehensive testing infrastructure (pytest with 90%+ coverage requirement)
- ✅ Code quality tools (ruff, black, isort, mypy)
- ✅ Security scanning (bandit, pip-audit)
- ✅ Complexity analysis (radon, xenon)
- ✅ Mutation testing by hand (mutmut)
- ✅ Pre-commit hooks (quality checks)
- ✅ CI/CD pipeline (GitHub Actions)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install dependencies
python -m pip install -r requirements.txt -r requirements-dev.txt

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
python -m {self.config.package_name}.main
```

Expected output:
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Run all quality checks (recommended before commit)
pre-commit run --all-files

# Or run individual checks:
./scripts/test.sh          # Run tests with coverage
./scripts/lint.sh          # Run linting
./scripts/format.sh --fix  # Auto-format code
./scripts/typecheck.sh     # Run type checking
./scripts/check-all.sh     # Run all checks
```

### Quality Tools

This project includes:

- **pytest**: Testing framework with 90%+ coverage requirement
- **ruff**: Fast Python linter (replaces flake8, isort, and more)
- **black**: Code formatter
- **isort**: Import sorting
- **mypy**: Static type checker
- **bandit**: Security linter
- **pip-audit**: Dependency vulnerability scanner
- **radon/xenon**: Code complexity analysis (≤10 cyclomatic complexity)
- **mutmut**: Mutation testing (≥80% mutation score recommended)
- **pre-commit**: Git hooks framework

### Project Structure

```
{self.config.project_name}/
├── {self.config.package_name}/     # Main package
│   ├── __init__.py
│   └── main.py
├── tests/                # Test suite
│   ├── __init__.py
│   └── test_main.py
├── scripts/              # Quality control scripts
│   ├── check-all.sh
│   ├── test.sh
│   ├── lint.sh
│   ├── format.sh
│   ├── typecheck.sh
│   ├── coverage.sh
│   ├── security.sh
│   ├── complexity.sh
│   └── mutation.sh
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── requirements.txt      # Runtime dependencies
├── requirements-dev.txt  # Development dependencies
├── pyproject.toml        # Tool configurations
└── .pre-commit-config.yaml  # Pre-commit hooks
```

### Testing

```bash
# Run tests
./scripts/test.sh

# Run tests with coverage report
./scripts/coverage.sh

# Run tests with HTML coverage report
./scripts/coverage.sh --html
# View htmlcov/index.html in browser
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required
- **Cyclomatic Complexity**: ≤10 per function
- **Mutation Score**: ≥80% recommended, checked by hand
- **All Linters**: Must pass with zero violations
- **Type Coverage**: 100% type hints

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Python projects from day one.
"""

    def _generate_typescript_readme(self) -> Path:
        """Generate TypeScript README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._typescript_readme_content())

    def _typescript_readme_content(self) -> str:
        """Generate TypeScript README.md content.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled TypeScript project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one, including:

- ✅ Comprehensive testing infrastructure (Jest with 90%+ coverage requirement)
- ✅ Code quality tools (ESLint, Prettier, TypeScript)
- ✅ Security scanning (npm audit)
- ✅ Type safety (strict TypeScript configuration)
- ✅ Pre-commit hooks (quality checks)
- ✅ CI/CD pipeline (GitHub Actions)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install dependencies
npm ci

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
npm run build
npm start
```

Expected output:
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Run every check, exactly as CI does
./scripts/check-all.sh

# Or run one at a time:
npm test

# Run tests with coverage
npm run test:coverage

# Run linter
npm run lint

# Run linter with auto-fix
npm run lint:fix

# Format code
npm run format

# Build project
npm run build
```

### Quality Tools

This project includes:

- **Jest**: Testing framework with 90%+ coverage requirement
- **ESLint**: JavaScript/TypeScript linter
- **Prettier**: Code formatter
- **TypeScript**: Static type checker
- **npm audit**: Dependency vulnerability scanner

### Project Structure

```
{self.config.project_name}/
├── src/                  # Source code
│   └── index.ts
├── tests/                # Test suite
│   └── index.test.ts
├── scripts/              # Quality control scripts
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── package.json          # Dependencies and scripts
├── tsconfig.json         # TypeScript configuration
├── jest.config.js        # Jest configuration
├── eslint.config.mjs     # ESLint configuration
└── .prettierrc           # Prettier configuration
```

### Testing

```bash
# Run tests
npm test

# Run tests with coverage
npm run test:coverage

# Run tests in watch mode
npm run test:watch
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required
- **Type Coverage**: 100% type safety with strict TypeScript
- **All Linters**: Must pass with zero violations
- **Code Style**: Enforced by Prettier

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality TypeScript projects from day one.
"""

    def _generate_go_readme(self) -> Path:
        """Generate Go README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._go_readme_content())

    def _go_readme_content(self) -> str:
        """Generate Go README.md content.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Go project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one, including:

- ✅ Comprehensive testing infrastructure (go test with 90%+ coverage requirement)
- ✅ Code quality tools (golangci-lint, with goimports formatting)
- ✅ Security scanning (govulncheck, plus gosec inside golangci-lint)
- ✅ Type safety (Go's strong typing system)
- ✅ Pre-commit hooks (quality checks)
- ✅ CI/CD pipeline (GitHub Actions)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Download dependencies. The scripts fetch their own pinned tools.
go mod download

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
go run ./...
```

Expected output:
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Every gate CI runs
./scripts/check-all.sh

# The pre-commit hooks, which CI also runs
pre-commit run --all-files

# One gate at a time
./scripts/format.sh --check
./scripts/lint.sh
./scripts/test.sh --coverage
./scripts/build.sh
./scripts/security.sh

# Fix the formatting
./scripts/format.sh --fix

# See which lines the tests miss
go tool cover -html=coverage.out

# Mutation testing (slow, and never in CI)
./scripts/mutation.sh
```

### Quality Tools

This project includes:

- **go test**: Built-in testing framework with 90%+ coverage requirement
- **golangci-lint**: Linting, goimports formatting and complexity ≤10
  (.golangci.yml)
- **govulncheck**: Scans dependencies and the standard library for known
  vulnerabilities
- **gremlins**: Mutation testing (.gremlins.yaml)

### Project Structure

```
{self.config.project_name}/
├── cmd/
│   └── {self.config.package_name}/
│       ├── main.go       # Entry point
│       └── main_test.go
├── scripts/              # Quality control scripts
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── .golangci.yml         # Lint and format rules
└── go.mod                # Go module definition
```

### Testing

```bash
# Run all tests
go test ./...

# Run tests with coverage
go test -cover ./...

# Run tests with verbose output
go test -v ./...

# Run tests with race detection
go test -race ./...
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required
- **Type Safety**: 100% compile-time type checking
- **All Linters**: Must pass with zero violations
- **Code Style**: Enforced by goimports

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Go projects from day one.
"""

    def _generate_rust_readme(self) -> Path:
        """Generate Rust README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._rust_readme_content())

    def _rust_readme_content(self) -> str:
        """Generate Rust README.md content.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Rust project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one, including:

- ✅ Comprehensive testing infrastructure (cargo test with 90%+ coverage requirement)
- ✅ Code quality tools (clippy, rustfmt)
- ✅ Complexity gate (lizard, cyclomatic complexity ≤10 in `./scripts/lint.sh`)
- ✅ Security scanning (cargo audit)
- ✅ Memory safety (Rust's ownership system)
- ✅ Pre-commit hooks (quality checks)
- ✅ CI/CD pipeline (GitHub Actions)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install the pinned toolchain and the tools the scripts use
rustup toolchain install
cargo install --locked cargo-llvm-cov@{CARGO_LLVM_COV_VERSION}
cargo install --locked cargo-audit@{CARGO_AUDIT_VERSION}
pipx install lizard=={LIZARD_VERSION}

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
cargo run
```

Expected output:
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Every gate CI runs
./scripts/check-all.sh

# The pre-commit hooks, which CI also runs
pre-commit run --all-files

# One gate at a time
./scripts/format.sh --check
./scripts/lint.sh
./scripts/test.sh --coverage
./scripts/build.sh
./scripts/security.sh

# Fix the formatting
./scripts/format.sh --fix

# Mutation testing (slow, and never in CI)
./scripts/mutation.sh
```

### Quality Tools

This project includes:

- **cargo test**: Built-in testing framework with 90%+ coverage requirement
- **clippy**: Rust linter for catching common mistakes
- **lizard**: Cyclomatic complexity ≤10 gate (`./scripts/lint.sh`)
- **rustfmt**: Official Rust code formatter
- **cargo audit**: Security vulnerability scanner
- **cargo-llvm-cov**: Code coverage tool
- **cargo-mutants**: Mutation testing

### Project Structure

```
{self.config.project_name}/
├── src/                  # Source code
│   ├── lib.rs
│   └── main.rs
├── tests/                # Integration tests
├── scripts/              # Quality control scripts
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── rust-toolchain.toml   # Pinned Rust version
├── Cargo.toml            # Package manifest
└── Cargo.lock            # Dependency lock file
```

### Testing

```bash
# Run all tests
cargo test

# Run tests with coverage
cargo llvm-cov --html

# Run tests with verbose output
cargo test -- --nocapture

# Run specific test
cargo test test_name
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required
- **Memory Safety**: Guaranteed by Rust's ownership system
- **All Linters**: Must pass with zero violations
- **Code Style**: Enforced by rustfmt

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Rust projects from day one.
"""

    def _generate_java_readme(self) -> Path:
        """Generate Java README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._java_readme_content())

    def _java_readme_content(self) -> str:
        """Generate Java README.md content.

        Only artifacts the scaffold actually generates carry a checkmark.
        With the #367 quality toolchain (Spotless, Maven-goal
        pre-commit hooks, quality scripts, the JaCoCo coverage gate, the
        pmd-ruleset.xml complexity companion, and the ArchUnit
        architecture test) joining the #366 foundation and its CI
        pipeline, every roadmap item is real and the 'Planned / coming
        soon' section is gone (the Kotlin #360 / C/C++ #365 precedent).
        The two-builds split is documented explicitly: the pure logic
        builds and tests with plain Maven anywhere, while the watch APK
        needs Android tooling (Android Studio / Gradle) the generator
        does not scaffold — the Tizen Studio precedent (#361).

        Returns:
            Content for README.md
        """
        display_name = self.config.project_name.replace("-", " ").title()
        package = android_package(self.config.package_name)
        package_path = android_package_path(self.config.package_name)

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Java Wear OS (legacy Android Wear)
project generated with Start Green Stay Green.

## Description

This Java scaffold is a quality-controlled legacy Android Wear
watch-app project — the maintenance path for existing Java watch apps.
The following are generated today:

- ✅ Wear OS app skeleton (`app/src/main/`): `AndroidManifest.xml` with
  the watch `uses-feature` and standalone metadata, a `MainActivity`
  rendered through an `androidx.wear.widget.BoxInsetLayout` layout
  (androidx.wear {ANDROIDX_WEAR_VERSION}; `WearableActivity` is
  deprecated), application ID `{package}`
- ✅ Pure-logic class (`src/main/java/{package_path}/Greeting.java`)
  testable without the Android SDK
- ✅ Maven build (`pom.xml`, Java {JAVA_RELEASE}) for the pure logic:
  JUnit 4 tests via Surefire, JaCoCo coverage gate (≥90% line), and the
  Spotless/Checkstyle/PMD/SpotBugs plugins every quality gate invokes
- ✅ JUnit 4 unit-test scaffold
  (`src/test/java/{package_path}/GreetingTest.java`)
- ✅ Code quality tools (google-java-format + Checkstyle + PMD, with
  the complexity gate in `pmd-ruleset.xml`)
- ✅ Pre-commit hooks (format, Maven-goal linters, secret scanning via
  gitleaks + detect-secrets)
- ✅ Quality scripts (`./scripts/check-all.sh` with the ≥90% JaCoCo
  coverage gate)
- ✅ Security scanning (SpotBugs, plus a dependency CVE scan with
  osv-scanner, via `./scripts/security.sh`)
- ✅ Architecture enforcement (ArchUnit test, `plans/architecture/`)
- ✅ CI/CD pipeline (`.github/workflows/ci.yml` — runs
  `./scripts/check-all.sh` on JDK 21 and 25, and every pre-commit hook)
- ✅ This README

## The two builds (read this first)

This project deliberately splits into two builds:

1. **Pure logic + unit tests — plain Maven, no Android SDK.** `pom.xml`
   builds only `src/main/java` and `src/test/java`, so `mvn test` and
   every quality goal run on any host — including the generated CI
   pipeline's runners.
2. **The watch app itself — Android tooling.** `app/src/main/` needs the
   Android SDK and the androidx.wear AAR
   (`androidx.wear:wear:{ANDROIDX_WEAR_VERSION}`), which plain Maven
   cannot consume — the android-maven-plugin is unmaintained, so this
   scaffold does not pretend Maven can produce the APK. Build the app
   with Android Studio (Gradle), adding `src/main/java/` as a source
   root so `MainActivity` resolves `Greeting`. That Gradle build is
   **not** generated by this scaffold.

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Build the pure logic and run its tests (needs JDK {JAVA_BUILD_JDK}+ and Maven;
# the formatter and linters are Maven plugins, so there is nothing to install)
mvn test

# Install the dependency CVE scanner that ./scripts/security.sh runs
# (other systems: https://google.github.io/osv-scanner/installation/)
brew install osv-scanner

# Install the pre-commit hooks
pre-commit install
```

## Usage

Run the pure-logic unit tests:

```bash
mvn test
```

To see the greeting on a watch, import the project into Android Studio
and assemble the `app/` module there (see *The two builds*).

Expected output (on the watch face):
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Run every quality gate (format, lint, tests + coverage, security)
./scripts/check-all.sh

# Or invoke the underlying Maven goals directly — the same goals the
# scripts, the pre-commit hooks, and CI run (pom.xml is the single
# source of tool versions and thresholds):
mvn test                          # JUnit 4 via Surefire
mvn clean verify                  # tests, coverage report, >=90% line bound
mvn spotless:check                # formatting (spotless:apply fixes it)
mvn checkstyle:check              # Checkstyle (google_checks)
mvn pmd:check                     # PMD + pmd-ruleset.xml CCN <=10 gate
mvn compile spotbugs:check        # SpotBugs (needs compiled classes)
```

> **Note:** CI runs these same gates on every push and pull request via
> the generated GitHub Actions pipeline (see *Quality Tools* below).

### Quality Tools

This scaffold currently includes:

- **JUnit 4**: Unit-test framework (run by Maven Surefire)
- **google-java-format**: Formatting, run by the Spotless Maven plugin
  (`./scripts/format.sh` checks, `--fix` writes; Google style, no
  config file by design)
- **Checkstyle**: Code style checker (google_checks, `./scripts/lint.sh`)
- **PMD**: Source analysis + cyclomatic complexity ≤10
  (`pmd-ruleset.xml` is the single home of the bound)
- **JaCoCo**: Coverage gate ≥90% line coverage
  (`./scripts/test.sh --coverage`; the bound lives in `pom.xml`. Only
  the Maven-built pure-logic sources count — `app/` needs the Android
  SDK, sits outside the Maven build, and is honestly outside the
  coverage denominator too)
- **SpotBugs**: Static bytecode analysis (`./scripts/security.sh`)
- **osv-scanner**: Dependency CVE scan over the packages Maven resolves
  (`./scripts/security.sh`; needs network access but no API key)
- **Pre-commit hooks**: google-java-format, Checkstyle/PMD/SpotBugs as
  Maven goals, gitleaks, detect-secrets
- **Architecture rules**: ArchUnit test (`plans/architecture/`; copy
  into `src/test/java/` to enforce — the README there explains)
- **CI pipeline**: GitHub Actions (`.github/workflows/ci.yml`) running
  `./scripts/check-all.sh` on JDK 21 and 25, plus every pre-commit hook

### Project Structure

```
{self.config.project_name}/
├── pom.xml                          # Maven build (pure logic only)
├── pmd-ruleset.xml                  # Complexity gate (CCN <=10)
├── .pre-commit-config.yaml          # Format/lint/secret-scan hooks
├── scripts/                         # check-all, format, lint, test,
│                                    # security
├── plans/architecture/              # ArchUnit test template
├── src/
│   ├── main/java/{package_path}/
│   │   └── Greeting.java            # Pure logic: greet()
│   └── test/java/{package_path}/
│       └── GreetingTest.java        # JUnit 4 scaffold
├── app/                             # Wear OS app (Android tooling)
│   └── src/main/
│       ├── AndroidManifest.xml      # Watch feature + standalone metadata
│       ├── java/{package_path}/
│       │   └── MainActivity.java    # BoxInsetLayout entry point
│       └── res/layout/
│           └── activity_main.xml    # androidx.wear.widget layout
└── .github/workflows/
    └── ci.yml                       # check-all.sh + pre-commit
```

### Testing

```bash
# Run all unit tests
mvn test

# Run a specific test class
mvn test -Dtest=GreetingTest

# View the coverage report after `mvn clean verify`
open target/site/jacoco/index.html
```

### Code Quality

This scaffold is a MAXIMUM QUALITY Java project. Today it provides:

- **Java {JAVA_RELEASE} with compile-time type checking**
  (`maven.compiler.release`)
- **JUnit 4 test scaffold**: ready for you to add tests
- **Coverage gate**: `./scripts/test.sh --coverage` enforces ≥90% line
  coverage via JaCoCo (`mvn verify`; the bound lives in `pom.xml`)
- **Complexity gate**: PMD fails on cyclomatic complexity >10
  (`pmd-ruleset.xml`)
- **Formatting & static analysis**: google-java-format, Checkstyle,
  PMD, and SpotBugs, locally and in pre-commit
- **Architecture enforcement**: ArchUnit layer rules
  (`plans/architecture/`)
- **CI enforcement**: every gate above also runs in GitHub Actions on
  every push and pull request, on JDK 21 and 25

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Java Wear OS watch projects from day one.
"""

    def _generate_csharp_readme(self) -> Path:
        """Generate C# README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._csharp_readme_content())

    def _csharp_readme_content(self) -> str:
        """Generate C# README.md content.

        Truthfully advertises the #370 quality toolchain: every
        artifact the README names (pre-commit hooks, quality scripts,
        the analyzer companions, the NetArchTest template, the CI
        workflow) is generated next to it, and the numeric gates are
        described by pointing at their single homes (the csproj for
        coverage, CodeMetricsConfig.txt for complexity) rather than
        inventing another copy.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()
        project = self.config.project_name

        return f"""# {project}

{display_name} - A quality-controlled C# project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one, including:

- ✅ Comprehensive testing infrastructure (xUnit; ≥90% line coverage
  enforced by Coverlet — the bound lives in `{project}.csproj`)
- ✅ Code quality tools (Roslyn analyzers as errors, dotnet format,
  cyclomatic complexity ≤10 via the CA1502 rule)
- ✅ Security scanning (SecurityCodeScan analyzer in every build +
  `dotnet list package --vulnerable --include-transitive` in
  `scripts/security.sh`)
- ✅ Pre-commit hooks (`.pre-commit-config.yaml`)
- ✅ Quality scripts (`./scripts/check-all.sh` and friends)
- ✅ Architecture enforcement (NetArchTest template in
  `plans/architecture/`)
- ✅ CI/CD pipeline (`.github/workflows/ci.yml`)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {project}

# Restore dependencies (needs the .NET {DOTNET_VERSION} SDK, see global.json)
dotnet restore

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
dotnet run
```

Expected output:
```
Hello from {project}!
```

## Development

### Running Quality Checks

```bash
# Everything at once (format, lint, tests + coverage, security)
./scripts/check-all.sh

# Run all tests
dotnet test

# Run tests with the ≥90% coverage gate (the bound lives in
# {project}.csproj — Threshold/ThresholdType/ThresholdStat — its
# single home; nothing on the command line restates it)
dotnet test /p:CollectCoverage=true

# Format code (fix in place)
dotnet format

# Check formatting (exits non-zero on unformatted code; this is what
# the pre-commit hook runs)
dotnet format --verify-no-changes

# Lint: the Roslyn analyzers run inside the compiler, and the csproj
# treats warnings as errors, so a plain build IS the lint gate
dotnet build
```

### Quality Tools

This project includes:

- **xUnit**: Testing framework
- **Coverlet** (`coverlet.msbuild`): Coverage with the ≥90% line bound
  pinned in `{project}.csproj`
- **Roslyn analyzers**: Static analysis in every `dotnet build`, with
  warnings promoted to errors by the csproj
- **CA1502 complexity gate**: Cyclomatic complexity ≤10; the rule is
  enabled in `.editorconfig` and its threshold lives in
  `CodeMetricsConfig.txt` (the single home of the number)
- **SecurityCodeScan**: Source-level security analysis as a Roslyn
  analyzer
- **dotnet format**: Code formatter (reads `.editorconfig`)
- **NetArchTest**: Architecture rules as an xUnit test (see below)
- **NuGet**: Package management; `scripts/security.sh` scans for
  vulnerable packages (needs network access, and fails without it)

### Architecture Enforcement

`plans/architecture/ArchitectureTest.cs` is a NetArchTest xUnit test
template enforcing the layered architecture. Wire it once:

```bash
# C# namespaces carry no directory-matching requirement, so a flat
# copy is correct:
cp plans/architecture/ArchitectureTest.cs tests/
dotnet test --filter FullyQualifiedName~ArchitectureTest
```

See `plans/architecture/README.md` for the layer matrix and the
documented enforcement limits.

### Project Structure

```
{project}/
├── src/                  # Application source code
│   └── Program.cs
├── tests/                # Test suite (xUnit)
│   └── MainTests.cs
├── scripts/              # Quality control scripts
├── plans/architecture/   # NetArchTest template + runner
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── .editorconfig         # Roslyn analyzer severities (enables CA1502)
├── CodeMetricsConfig.txt # CA1502 complexity threshold (≤10)
├── global.json           # .NET SDK version, for CI and for you
└── {project}.csproj  # Project file (coverage gate + analyzer policy)
```

### Testing

```bash
# Run all tests
dotnet test

# Run tests with coverage (gate enforced by the csproj)
dotnet test /p:CollectCoverage=true

# Run tests with verbose output
dotnet test -v detailed

# Run specific test
dotnet test --filter "FullyQualifiedName~TestName"
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required (Coverlet, bound in the csproj)
- **Complexity**: ≤10 per method (CA1502, bound in
  CodeMetricsConfig.txt)
- **Type Safety**: 100% compile-time type checking (nullable enabled)
- **All Analyzers**: Must pass with zero violations (warnings are
  errors)
- **Code Style**: Enforced by dotnet format

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality C# projects from day one.
"""

    def _generate_ruby_readme(self) -> Path:
        """Generate Ruby README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._ruby_readme_content())

    def _ruby_readme_content(self) -> str:
        """Generate Ruby README.md content.

        Only artifacts the scaffold actually generates carry a
        checkmark (the truthfulness contract). With the #373 quality
        toolchain (RuboCop via pre-commit and scripts, the SimpleCov
        ≥90% coverage gate in spec_helper.rb, bundler-audit, the
        Packwerk architecture configs) every advertised item is real;
        the pre-#373 claims (Reek, Sorbet/RBS, Brakeman, lib/main.rb,
        Gemfile.lock) named tools and files init never emits.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()
        package_name = self.config.package_name

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Ruby project generated with
Start Green Stay Green.

## Description

This project was generated with maximum quality standards from day one,
including:

- ✅ Comprehensive testing infrastructure (RSpec with a 90%+ SimpleCov
  coverage gate, activated by `COVERAGE=true` — the bound lives in
  `spec/spec_helper.rb`)
- ✅ Code quality tools (RuboCop: format, lint, complexity ≤10 via
  `Metrics/CyclomaticComplexity`, and the Security cop department —
  policy in `.rubocop.yml`)
- ✅ Security scanning (bundler-audit dependency CVE scan via
  `./scripts/security.sh`; gitleaks + detect-secrets in pre-commit.
  Brakeman applies once Rails is adopted — it errors on plain-Ruby
  projects, so it is documented rather than wired.)
- ✅ Architecture enforcement (Packwerk configs in `plans/architecture/`
  — see `packwerk.yml` there for the activation step and honest
  enforcement limits)
- ✅ Pre-commit hooks (RuboCop check-mode plus shared hygiene and
  secret scanning)
- ✅ Quality scripts (`./scripts/check-all.sh`)
- ✅ CI/CD pipeline (`.github/workflows/ci.yml`)
- ✅ AI-assisted development (Claude Code skills and subagents)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install dependencies
bundle install

# Install pre-commit hooks
pre-commit install
```

## Usage

Run the Hello World application:

```bash
bundle exec ruby lib/{package_name}.rb
```

Expected output:
```
Hello from {self.config.project_name}!
```

## Development

### Running Quality Checks

```bash
# Run everything (format check, lint, coverage-gated tests, security)
./scripts/check-all.sh

# Run all tests
bundle exec rspec

# Run tests with the >=90% coverage gate
./scripts/test.sh --coverage

# Run RuboCop (full cop set: lint, style, complexity, security cops)
bundle exec rubocop

# Auto-fix correctable offenses
./scripts/format.sh

# Run the dependency CVE scan
./scripts/security.sh

# Run the architecture check (after the one-time wiring documented in
# plans/architecture/packwerk.yml)
./plans/architecture/run-check.sh
```

### Quality Tools

This project includes:

- **RSpec**: Testing framework
- **SimpleCov**: Code coverage with a ≥90% bound (single home:
  `spec/spec_helper.rb`)
- **RuboCop**: Formatter, linter, complexity gate (≤10), and
  source-level security cops (single home: `.rubocop.yml`)
- **bundler-audit**: Dependency CVE scanning against the
  ruby-advisory-db
- **Packwerk**: Package boundary enforcement (configs parked in
  `plans/architecture/`)
- **Bundler**: Dependency management

### Project Structure

```
{self.config.project_name}/
├── lib/                  # Application source code
│   └── {package_name}.rb
├── spec/                 # Test suite
│   ├── spec_helper.rb    # RSpec config + the SimpleCov >=90% bound
│   └── {package_name}_spec.rb
├── scripts/              # Quality control scripts
├── plans/architecture/   # Packwerk configs (parked; see packwerk.yml)
├── .github/workflows/    # CI/CD pipelines
├── .claude/              # AI subagents and skills
├── Gemfile               # Dependency definition (quality gems pinned)
└── .rubocop.yml          # RuboCop policy (complexity <=10 lives here)
```

### Testing

```bash
# Run all tests
bundle exec rspec

# Run tests with the coverage gate (the bound lives in spec_helper.rb)
COVERAGE=true bundle exec rspec

# View the coverage report
open coverage/index.html

# Run a specific spec file
bundle exec rspec spec/{package_name}_spec.rb

# Run tests with documentation format
bundle exec rspec --format documentation
```

### Code Quality

This project maintains MAXIMUM QUALITY standards:

- **Test Coverage**: ≥90% required (SimpleCov, gated in CI and
  `./scripts/test.sh --coverage`)
- **Code Style**: Enforced by RuboCop (check-mode in pre-commit;
  `./scripts/format.sh` owns the fixing path)
- **Complexity**: ≤10 per method (`Metrics/CyclomaticComplexity` in
  `.rubocop.yml`)
- **All Linters**: Must pass with zero violations

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Ruby projects from day one.
"""

    def _generate_swift_readme(self) -> Path:
        """Generate Swift README.md.

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._swift_readme_content())

    def _swift_readme_content(self) -> str:
        """Generate Swift README.md content.

        Only artifacts the scaffold actually generates carry a checkmark.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()
        module = swift_module_name(self.config.package_name)
        type_name = swift_type_name(self.config.package_name)

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Swift watchOS project generated with
Start Green Stay Green.

## Description

This Swift scaffold is a quality-controlled watchOS project. The following
are generated today:

- ✅ Apple Watch (watchOS) app target built with SwiftUI
- ✅ Swift Package Manager manifest (Package.swift)
- ✅ XCTest test target
- ✅ Code quality tools (SwiftLint in .swiftlint.yml, swift-format in
  .swift-format)
- ✅ Pre-commit hooks (format, lint, secret scanning via gitleaks)
- ✅ Quality scripts (./scripts/check-all.sh with a 90%+ coverage gate)
- ✅ Security & dead-code scanning (OSV-Scanner and Periphery via
  ./scripts/security.sh)
- ✅ Architecture enforcement (SwiftLint custom rules)
- ✅ CI/CD pipeline (.github/workflows/ci.yml, on a macOS runner)
- ✅ This README

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install the quality tools (swift-format ships with Xcode)
brew install swiftlint osv-scanner periphery

# Install the pre-commit hooks
pre-commit install
```

## Usage

Open the package in Xcode to run the SwiftUI app on the Apple Watch
simulator:

```bash
open Package.swift
```

Expected output (in the watchOS app UI):
```
Hello from {self.config.project_name}!
```

## Development

### Building and Testing

```bash
# Every gate CI runs
./scripts/check-all.sh

# The pre-commit hooks, which CI also runs
pre-commit run --all-files

# One gate at a time
./scripts/format.sh --check
./scripts/lint.sh
./scripts/test.sh --coverage
./scripts/build.sh
./scripts/security.sh

# Fix the formatting
./scripts/format.sh --fix

# A quick build for the Mac (./scripts/build.sh builds for the watch)
swift build
```

The scripts need a Mac with Xcode 16 or later and its watchOS platform.

### Quality Tools

This scaffold currently includes:

- **XCTest**: Built-in testing framework
- **Swift Package Manager**: Dependency management and build tooling
- **SwiftLint**: Linting with cyclomatic complexity ≤10 (.swiftlint.yml)
- **swift-format**: Code formatting (.swift-format, ./scripts/format.sh)
- **OSV-Scanner**: Known vulnerabilities in packages (./scripts/security.sh)
- **Periphery**: Dead-code detection (./scripts/security.sh)
- **Pre-commit hooks**: swift-format, SwiftLint, gitleaks, detect-secrets
- **Architecture rules**: SwiftLint custom rules (plans/architecture/)
- **CI pipeline**: GitHub Actions (.github/workflows/ci.yml) on a macOS
  runner, with one job for ./scripts/check-all.sh and one for pre-commit

### Project Structure

```
{self.config.project_name}/
├── Sources/             # Swift source code (watchOS app target)
│   └── {module}/
│       ├── {type_name}App.swift  # SwiftUI @main App entry
│       └── ContentView.swift     # SwiftUI watchOS view
├── Tests/               # XCTest test target
└── Package.swift        # Swift Package Manager manifest
```

### Testing

```bash
# Run all tests
swift test

# Run tests with code coverage
swift test --enable-code-coverage

# Run a specific test
swift test --filter TestName
```

### Code Quality

This scaffold is a MAXIMUM QUALITY Swift project. Today it provides:

- **Type Safety**: 100% compile-time type checking (inherent to Swift)
- **Coverage gate**: ./scripts/test.sh --coverage enforces ≥90% line coverage
- **Complexity gate**: SwiftLint errors on cyclomatic complexity >10
- **Formatting & linting**: swift-format and SwiftLint, locally and in
  pre-commit
- **CI enforcement**: every gate above also runs in GitHub Actions

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Swift watchOS projects from day one.
"""

    def _generate_kotlin_readme(self) -> Path:
        """Generate the Kotlin Wear OS README.md (#356).

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._kotlin_readme_content())

    def _kotlin_readme_content(self) -> str:
        """Generate Kotlin README.md content.

        Only artifacts the scaffold actually generates carry a checkmark.
        With the #357 quality toolchain (ktlint/detekt, pre-commit hooks,
        quality scripts, Kover coverage gate, Konsist architecture test)
        and the #358 CI pipeline both generated, every roadmap item is
        real and the 'Planned / coming soon' section is gone (#360). The
        Gradle wrapper is a documented optional step: binary artifacts
        are never scaffolded, and the scripts work without it.

        Returns:
            Content for README.md
        """
        # Convert project name to title case for display
        display_name = self.config.project_name.replace("-", " ").title()
        namespace = android_package(self.config.package_name)
        package_path = android_package_path(self.config.package_name)

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled Kotlin Wear OS project generated with
Start Green Stay Green.

## Description

This Kotlin scaffold is a quality-controlled Wear OS (Galaxy Watch 4+ /
Wear OS 3) project. The following are generated today:

- ✅ Wear OS app target built with Jetpack Compose for Wear OS
  (androidx.wear.compose)
- ✅ Gradle (Kotlin DSL) manifests (settings.gradle.kts, build.gradle.kts,
  gradle.properties, app/build.gradle.kts)
- ✅ AndroidManifest.xml with the `wear` device profile (watch hardware
  feature + standalone app metadata)
- ✅ JUnit unit-test scaffold (app/src/test), with a Robolectric test
  that starts the app on a simulated round watch
- ✅ Code quality tools (ktlint + detekt, configured in detekt.yml)
- ✅ Pre-commit hooks (format, static analysis, secret scanning via gitleaks)
- ✅ Quality scripts (./scripts/check-all.sh with a 90%+ Kover coverage gate)
- ✅ Security scanning (dependency CVEs, osv-scanner via ./scripts/security.sh)
- ✅ Architecture enforcement (Konsist test, plans/architecture/)
- ✅ CI/CD pipeline (.github/workflows/ci.yml — runs
  ./scripts/check-all.sh, debug APK build included, and every
  pre-commit hook)
- ✅ This README

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# You need JDK {KOTLIN_BUILD_JDK}, the Android SDK (ANDROID_HOME) and Gradle.
# Gradle downloads ktlint and detekt itself. osv-scanner is the dependency
# CVE scanner that ./scripts/security.sh runs.
brew install gradle osv-scanner

# Optional: the Gradle wrapper (gradlew + its jar) is NOT generated,
# because binary artifacts are never scaffolded. Once you create it, the
# scripts and hooks use it instead of the installed Gradle:
gradle wrapper --gradle-version {GRADLE_WRAPPER_VERSION}

# Install the pre-commit hooks
pre-commit install
```

## Usage

Build the Wear OS Hello World app:

```bash
gradle assembleDebug
```

Run it on a Wear OS emulator or a paired watch via Android Studio
(Run > Run 'app' with a Wear OS device profile selected).

Expected output (in the watch UI):
```
Hello from {self.config.project_name}!
```

## Development

### Building and Testing

```bash
# Build the app
gradle assembleDebug

# Run the JVM unit tests
gradle testDebugUnitTest

# Run every quality gate (format, lint, tests + coverage, security)
./scripts/check-all.sh
```

> **Note:** CI runs these same gates on every push and pull request via
> the generated GitHub Actions pipeline (see *Quality Tools* below). CI
> installs Gradle {GRADLE_WRAPPER_VERSION} itself, so it needs no wrapper.

### Quality Tools

This scaffold currently includes:

- **JUnit**: JVM unit-test scaffold (no emulator required)
- **Gradle (Kotlin DSL)**: Dependency management and build tooling
- **ktlint**: Formatting and code-style linting (./scripts/format.sh)
- **detekt**: Static analysis with cyclomatic complexity ≤10 (detekt.yml)
- **Kover**: Coverage gate ≥90% on the debug variant (app/build.gradle.kts)
- **osv-scanner**: Dependency CVE scan (./scripts/security.sh; no API key)
- **Pre-commit hooks**: ktlint, detekt, gitleaks, detect-secrets
- **Architecture rules**: Konsist test (plans/architecture/)
- **CI pipeline**: GitHub Actions (.github/workflows/ci.yml) running
  ./scripts/check-all.sh and every pre-commit hook on ubuntu with
  JDK {KOTLIN_BUILD_JDK}

### Project Structure

```
{self.config.project_name}/
├── settings.gradle.kts      # Root project + :app module wiring
├── build.gradle.kts         # Plugin versions (AGP, Kotlin, Compose)
├── gradle.properties        # AndroidX opt-in, JVM settings
└── app/
    ├── build.gradle.kts     # Wear OS app module ({namespace})
    └── src/
        ├── main/
        │   ├── AndroidManifest.xml          # wear device profile
        │   └── kotlin/{package_path}/
        │       ├── Greeting.kt              # Pure logic: greeting()
        │       └── MainActivity.kt          # Compose for Wear OS UI
        └── test/
            └── kotlin/{package_path}/
                ├── GreetingTest.kt          # JUnit scaffold
                └── MainActivityTest.kt      # Compose UI test (Robolectric)
```

### Testing

```bash
# Run all unit tests
gradle testDebugUnitTest

# Run a specific test class
gradle testDebugUnitTest --tests "{namespace}.GreetingTest"
```

### Code Quality

This scaffold is a MAXIMUM QUALITY Kotlin project. Today it provides:

- **Type Safety**: 100% compile-time type checking (inherent to Kotlin)
- **JUnit test scaffold**: ready for you to add tests
- **Coverage gate**: ./scripts/test.sh --coverage enforces ≥90% line
  coverage via Kover (koverVerifyDebug)
- **Complexity gate**: detekt errors on cyclomatic complexity >10
- **Formatting & static analysis**: ktlint and detekt, locally and in
  pre-commit
- **CI enforcement**: every gate above also runs in GitHub Actions on
  every push and pull request

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality Kotlin Wear OS projects from day one.
"""

    def _generate_cpp_readme(self) -> Path:
        """Generate the C/C++ Tizen watch-app README.md (#361).

        Returns:
            Path to generated README.md
        """
        readme_path = self.output_dir / "README.md"
        return self._write_readme(readme_path, self._cpp_readme_content())

    def _cpp_readme_content(self) -> str:
        """Generate C/C++ README.md content.

        Only artifacts the scaffold actually generates carry a checkmark.
        With the #362 quality toolchain (clang-format/clang-tidy/cppcheck,
        pre-commit hooks, quality scripts with the gcovr coverage gate,
        lizard complexity, flawfinder, include-boundary architecture
        checker) and the #363 CI pipeline both generated, every roadmap
        item is real and the 'Planned / coming soon' section is gone
        (#365). The Tizen Studio split is documented explicitly: unit
        tests build with plain CMake + Conan (locally and in CI), while
        ``.tpk`` packaging needs the Tizen Studio CLI, which cannot be
        generated or installed by the scaffold — or provisioned on a CI
        runner.

        Returns:
            Content for README.md
        """
        display_name = self.config.project_name.replace("-", " ").title()
        app_id = tizen_app_id(self.config.package_name)
        namespace = cpp_identifier(self.config.package_name)

        return f"""# {self.config.project_name}

{display_name} - A quality-controlled C/C++ Tizen watch-app project generated
with Start Green Stay Green.

## Description

This C/C++ scaffold is the foundation of a quality-controlled Tizen native
(Samsung Galaxy Watch) project. The following are generated today:

- ✅ Tizen native watch-app target (appcore `watch_app` lifecycle + EFL UI,
  `src/main.cpp`)
- ✅ Pure-logic library (`src/greeting.cpp` + `inc/greeting.h`) testable
  without Tizen Studio
- ✅ `tizen-manifest.xml` watch-application manifest (wearable profile,
  app ID `{app_id}`)
- ✅ CMake build (`CMakeLists.txt`, CMake ≥{CMAKE_MINIMUM_VERSION},
  C++{CPP_STANDARD}) and Conan manifest (`conanfile.txt`)
- ✅ Catch2 {CATCH2_VERSION} unit-test scaffold (`tests/test_greeting.cpp`)
- ✅ Code quality tools (clang-format + clang-tidy + cppcheck, configured
  in `.clang-format` / `.clang-tidy`)
- ✅ Pre-commit hooks (format, static analysis, secret scanning via gitleaks)
- ✅ Quality scripts (`./scripts/check-all.sh` with a 90%+ gcovr coverage gate)
- ✅ Complexity gate (lizard, cyclomatic complexity ≤10 in `./scripts/lint.sh`)
- ✅ Security scanning (flawfinder, plus a dependency CVE scan with
  osv-scanner, via `./scripts/security.sh`)
- ✅ Architecture enforcement (include-boundary checker, `plans/architecture/`)
- ✅ CI/CD pipeline (`.github/workflows/ci.yml` — runs
  `./scripts/check-all.sh` and every pre-commit hook)
- ✅ This README

## The two builds (read this first)

This project deliberately splits into two builds:

1. **Pure logic + unit tests — plain CMake + Conan, no Tizen Studio.**
   `CMakeLists.txt` builds only the `greeting` library and its Catch2
   tests, so the tests run on any host — including the generated CI
   pipeline's ubuntu runners.
2. **The watch app itself — Tizen Studio.** `src/main.cpp` needs the
   Tizen native SDK headers (`watch_app.h`, EFL), and the installable
   `.tpk` package is produced by the Tizen Studio CLI
   (`tizen build-native` / `tizen package`). Tizen Studio is **not**
   generated or installed by this scaffold — and is distributed only as
   a manual GUI installer no CI runner can provision, so `.tpk`
   packaging stays a local step. Install it from
   https://developer.tizen.org/development/tizen-studio and import this
   project.

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd {self.config.project_name}

# Install the quality toolchain
# macOS (clang-tidy ships in the keg-only llvm formula; add its bin to PATH)
brew install cmake llvm cppcheck osv-scanner pipx
# Debian/Ubuntu (osv-scanner: https://google.github.io/osv-scanner/installation/):
# apt-get install cmake clang-tidy cppcheck pipx
pipx install clang-format==18.1.8
pipx install conan==2.29.0
pipx install flawfinder==2.0.20
pipx install gcovr==8.9
pipx install lizard==1.23.0

# Install the Conan-managed test dependency (Catch2)
conan profile detect --exist-ok
conan install . --output-folder=build --build=missing

# Install the pre-commit hooks
pre-commit install
```

## Usage

Build the pure-logic library and unit tests (no Tizen Studio needed):

```bash
cmake -B build -S . \\
    -DCMAKE_TOOLCHAIN_FILE=build/conan_toolchain.cmake \\
    -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

To run the watch app on a Galaxy Watch or the Tizen emulator, import the
project into Tizen Studio and package it there (see *The two builds*).

Expected output (on the watch face):
```
Hello from {self.config.project_name}!
```

## Development

### Building and Testing

```bash
# Configure and build (after `conan install`, see Installation)
cmake --build build

# Run the Catch2 unit tests
ctest --test-dir build

# Run every quality gate (format, lint, tests + coverage, security)
./scripts/check-all.sh
```

> **Note:** CI runs these same gates on every push and pull request via
> the generated GitHub Actions pipeline (see *Quality Tools* below). The
> quality job invokes the generated scripts themselves, so CI can never
> drift from what `./scripts/check-all.sh` enforces locally.

### Quality Tools

This scaffold currently includes:

- **Catch2**: Unit-test framework (managed by Conan, runs via CTest)
- **CMake + Conan**: Build system and dependency management
- **clang-format**: Formatting (`.clang-format`, `./scripts/format.sh`)
- **clang-tidy + cppcheck**: Static analysis incl. clang-analyzer security
  checks (`.clang-tidy`, `./scripts/lint.sh`)
- **lizard**: Cyclomatic complexity ≤10 gate (`./scripts/lint.sh`)
- **gcov/gcovr**: Coverage gate ≥90% (`./scripts/test.sh --coverage`;
  instrumentation via the `ENABLE_COVERAGE` CMake option)
- **flawfinder**: CWE-mapped dangerous-API scan (`./scripts/security.sh`)
- **osv-scanner**: Dependency CVE scan over the packages Conan resolves
  (`./scripts/security.sh`; needs network access but no API key)
- **Pre-commit hooks**: clang-format, clang-tidy, cppcheck, gitleaks,
  detect-secrets
- **Architecture rules**: include-boundary checker (`plans/architecture/`)
- **CI pipeline**: GitHub Actions (`.github/workflows/ci.yml`) running
  `./scripts/check-all.sh` and every pre-commit hook on ubuntu with gcc

### Project Structure

```
{self.config.project_name}/
├── CMakeLists.txt           # Pure-logic library + Catch2 tests
├── conanfile.txt            # Conan 2 manifest (Catch2)
├── tizen-manifest.xml       # Watch application manifest ({app_id})
├── inc/
│   └── greeting.h           # Pure-logic header (namespace {namespace})
├── src/
│   ├── greeting.cpp         # Pure logic: format_greeting()
│   └── main.cpp             # Tizen watch_app + EFL entry (Tizen Studio)
├── res/                     # Private resources (see res/README.md)
├── shared/res/              # Launcher icon goes here (see README note)
└── tests/
    └── test_greeting.cpp    # Catch2 scaffold
```

### Testing

```bash
# Run all unit tests
ctest --test-dir build

# Run the test binary directly with Catch2's CLI
./build/greeting_tests "[greeting]"
```

### Code Quality

This scaffold is a MAXIMUM QUALITY C/C++ project. Today it provides:

- **C++{CPP_STANDARD} with strict standard conformance**: \
`CMAKE_CXX_STANDARD_REQUIRED ON`, extensions off
- **Catch2 test scaffold**: ready for you to add tests
- **Coverage gate**: `./scripts/test.sh --coverage` enforces ≥90% line
  coverage via gcov/gcovr (only the host-built pure-logic sources count;
  `src/main.cpp` needs the Tizen SDK and sits outside the host build,
  so it is honestly outside the coverage denominator too)
- **Complexity gate**: lizard fails on cyclomatic complexity >10
- **Formatting & static analysis**: clang-format, clang-tidy, and
  cppcheck, locally and in pre-commit
- **CI enforcement**: every gate above also runs in GitHub Actions on
  every push and pull request

## License

{self.config.project_license.readme_text}

## Attribution

Generated with [Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green)
- Maximum quality C/C++ Tizen watch projects from day one.
"""
