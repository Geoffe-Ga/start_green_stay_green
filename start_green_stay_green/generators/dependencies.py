"""Dependencies file generator.

Generates dependency files for target projects (requirements.txt, requirements-dev.txt,
pyproject.toml) with appropriate dependencies and tool configurations.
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
from start_green_stay_green.utils.csharp import COVERLET_MSBUILD_VERSION
from start_green_stay_green.utils.csharp import DOTNET_SDK_VERSION
from start_green_stay_green.utils.csharp import DOTNET_VERSION
from start_green_stay_green.utils.csharp import NETARCHTEST_RULES_VERSION
from start_green_stay_green.utils.csharp import SECURITY_CODE_SCAN_VERSION
from start_green_stay_green.utils.csharp import TEST_SDK_VERSION
from start_green_stay_green.utils.csharp import XUNIT_RUNNER_VERSION
from start_green_stay_green.utils.csharp import XUNIT_VERSION
from start_green_stay_green.utils.java import ARCHUNIT_VERSION
from start_green_stay_green.utils.java import CHECKSTYLE_PLUGIN_VERSION
from start_green_stay_green.utils.java import CHECKSTYLE_VERSION
from start_green_stay_green.utils.java import CYCLONEDX_PLUGIN_VERSION
from start_green_stay_green.utils.java import GOOGLE_JAVA_FORMAT_VERSION
from start_green_stay_green.utils.java import JACOCO_VERSION
from start_green_stay_green.utils.java import JAVA_RELEASE
from start_green_stay_green.utils.java import JUNIT4_VERSION
from start_green_stay_green.utils.java import MAVEN_COMPILER_PLUGIN_VERSION
from start_green_stay_green.utils.java import PMD_PLUGIN_VERSION
from start_green_stay_green.utils.java import SPOTBUGS_PLUGIN_VERSION
from start_green_stay_green.utils.java import SPOTLESS_PLUGIN_VERSION
from start_green_stay_green.utils.java import SUREFIRE_VERSION
from start_green_stay_green.utils.java import android_package
from start_green_stay_green.utils.kotlin import ACTIVITY_COMPOSE_VERSION
from start_green_stay_green.utils.kotlin import AGP_VERSION
from start_green_stay_green.utils.kotlin import COMPILE_SDK
from start_green_stay_green.utils.kotlin import COMPILE_SDK_MINOR
from start_green_stay_green.utils.kotlin import COMPOSE_BOM_VERSION
from start_green_stay_green.utils.kotlin import DETEKT_VERSION
from start_green_stay_green.utils.kotlin import GRADLE_WRAPPER_VERSION
from start_green_stay_green.utils.kotlin import JUNIT_VERSION
from start_green_stay_green.utils.kotlin import KONSIST_VERSION
from start_green_stay_green.utils.kotlin import KOTLIN_VERSION
from start_green_stay_green.utils.kotlin import KOVER_VERSION
from start_green_stay_green.utils.kotlin import KTLINT_VERSION
from start_green_stay_green.utils.kotlin import LINT_TOOL_FIXES
from start_green_stay_green.utils.kotlin import ROBOLECTRIC_VERSION
from start_green_stay_green.utils.kotlin import TARGET_SDK
from start_green_stay_green.utils.kotlin import WEAR_COMPOSE_VERSION
from start_green_stay_green.utils.ruby import ruby_gemfile
from start_green_stay_green.utils.swift import package_swift

if TYPE_CHECKING:
    from start_green_stay_green.utils.file_writer import FileWriter


@dataclass(frozen=True)
class DependencyConfig:
    """Configuration for dependency file generation.

    Attributes:
        project_name: Name of the project (e.g., "my-project")
        language: Programming language (python, typescript, go, rust, etc.)
        package_name: Name of the main package/module (e.g., "my_project")
    """

    project_name: str
    language: str
    package_name: str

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


class DependenciesGenerator(BaseGenerator):
    """Generate dependency files for target projects.

    This generator creates dependency files (requirements.txt, requirements-dev.txt,
    pyproject.toml) with appropriate dependencies and tool configurations for the
    target project's language and tooling.

    All 10 supported languages (python, typescript, go, rust, java, csharp,
    ruby, swift, kotlin, cpp) are available at the generator level, and all
    of them run the full CLI pipeline (``sgsg init``): Kotlin graduated
    with #357/#358, C/C++ with #362/#363, Java with #366/#367, C# with
    #370, and Ruby with #373.

    Attributes:
        output_dir: Directory where dependency files will be written
        config: Configuration for dependency file generation
    """

    def __init__(
        self,
        output_dir: Path,
        config: DependencyConfig,
        *,
        file_writer: FileWriter | None = None,
    ) -> None:
        """Initialize the Dependencies Generator.

        Args:
            output_dir: Directory where dependency files will be created
            config: DependencyConfig with project settings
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

    def generate(self) -> dict[str, Any]:
        """Generate all dependency files.

        Returns:
            Dictionary mapping file names to their generated file paths

        Raises:
            GenerationError: If generation fails
            ValueError: If configuration is invalid
        """
        # Validate language is supported
        validate_language(self.config.language)

        # Dispatch to language-specific generator
        generators = {
            "python": self._generate_python_dependencies,
            "typescript": self._generate_typescript_dependencies,
            "go": self._generate_go_dependencies,
            "rust": self._generate_rust_dependencies,
            "java": self._generate_java_dependencies,
            "csharp": self._generate_csharp_dependencies,
            "ruby": self._generate_ruby_dependencies,
            "swift": self._generate_swift_dependencies,
            "kotlin": self._generate_kotlin_dependencies,
            "cpp": self._generate_cpp_dependencies,
        }
        return generators[self.config.language]()

    def _generate_python_dependencies(self) -> dict[str, Path]:
        """Generate Python dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate requirements.txt (empty for Hello World)
        files["requirements.txt"] = self._write_file(
            "requirements.txt",
            self._python_requirements_txt(),
        )

        # Generate requirements-dev.txt (all dev tools)
        files["requirements-dev.txt"] = self._write_file(
            "requirements-dev.txt",
            self._python_requirements_dev_txt(),
        )

        # Generate pyproject.toml (project metadata + tool configs)
        files["pyproject.toml"] = self._write_file(
            "pyproject.toml",
            self._python_pyproject_toml(),
        )

        return files

    def _write_file(self, filename: str, content: str) -> Path:
        """Write a dependency file to disk.

        If a FileWriter is configured, delegates to it for existence checking.
        Otherwise, writes directly (original behavior).

        Args:
            filename: Name of the file to write
            content: Content to write to the file

        Returns:
            Path to the written file

        Raises:
            GenerationError: If file cannot be written
        """
        file_path = self.output_dir / filename

        if self._file_writer is not None:
            self._file_writer.write_file(file_path, content)
            return file_path

        try:
            file_path.write_text(content, encoding="utf-8")
        except OSError as e:
            msg = f"Failed to write {filename}: {e}"
            raise GenerationError(msg, cause=e) from e
        return file_path

    def _python_requirements_txt(self) -> str:
        """Generate Python requirements.txt content.

        Returns:
            Content for requirements.txt (empty for Hello World starter)
        """
        return """# Runtime dependencies
# Add your production dependencies here
"""

    def _python_requirements_dev_txt(self) -> str:
        """Generate Python requirements-dev.txt content.

        Returns:
            Content for requirements-dev.txt with all dev tools
        """
        return """# Development dependencies
# Testing
pytest>=7.4.0
pytest-cov>=4.1.0
pytest-mock>=3.12.0
pytest-asyncio>=0.21.0
pytest-timeout>=2.1.0
pytest-xdist>=3.3.0

# Code quality
ruff>=0.1.0
black>=23.0.0
isort>=5.12.0
mypy>=1.5.0
pylint>=3.0.0
vulture>=2.10

# Security
bandit>=1.7.5
pip-audit>=2.7.0
# pip-audit reads the whole environment. The pip and setuptools that a new
# Python 3.11 virtual environment starts with have known vulnerabilities.
pip>=26.2
setuptools>=84.1.0

# Complexity analysis
radon>=6.0.0
xenon>=0.9.0

# Mutation testing
# Upper-bounded: 3.x renamed [tool.mutmut]'s config keys (paths_to_mutate/
# tests_dir -> different schema), so an unbounded pin resolves to 3.x and
# crashes against the 2.x-schema config generated below.
mutmut>=2.4.0,<3.0.0

# Pre-commit hooks
pre-commit>=3.4.0

# YAML parsing (used by scripts/collect_metrics.py when
# --enable-live-dashboard is passed)
PyYAML>=6.0.0

# Type stubs
types-PyYAML>=6.0.0
"""

    def _python_pyproject_toml(self) -> str:
        """Generate Python pyproject.toml content.

        Returns:
            Content for pyproject.toml with project metadata and tool configs
        """
        return f"""# pyproject.toml - Python project configuration

[project]
name = "{self.config.project_name}"
version = "0.1.0"
description = "A quality-controlled Python project"
readme = "README.md"
requires-python = ">=3.11"
license = {{ text = "MIT" }}
authors = [
    {{ name = "Generated by SGSG" }}
]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.4.0",
    "pytest-cov>=4.1.0",
    "ruff>=0.1.0",
    "black>=23.0.0",
    "isort>=5.12.0",
    "mypy>=1.5.0",
    "pylint>=3.0.0",
    "vulture>=2.10",
    "bandit>=1.7.5",
    "pip-audit>=2.7.0",
    "radon>=6.0.0",
    "xenon>=0.9.0",
    "mutmut>=2.4.0,<3.0.0",
    "pre-commit>=3.4.0",
    "PyYAML>=6.0.0",
]

[build-system]
requires = ["setuptools>=68.0", "wheel"]
build-backend = "setuptools.build_meta"

# Name the package: with plans/ and scripts/ beside it, setuptools can't
# tell which folder to build.
[tool.setuptools.packages.find]
include = ["{self.config.package_name}", "{self.config.package_name}.*"]

[tool.black]
line-length = 88
target-version = ["py311", "py312", "py313"]
include = '\\.pyi?$'

[tool.isort]
profile = "black"
line_length = 88
multi_line_output = 3
include_trailing_comma = true
force_grid_wrap = 0
use_parentheses = true
ensure_newline_before_comments = true

[tool.pytest.ini_options]
minversion = "7.0"
addopts = [
    "-ra",
    "--strict-markers",
    "--strict-config",
    "--cov={self.config.package_name}",
    "--cov-branch",
    "--cov-report=term-missing:skip-covered",
    "--cov-report=html",
    "--cov-report=xml",
    "--cov-fail-under=90",
]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
markers = [
    "integration: marks tests as integration tests",
    "e2e: marks tests as end-to-end tests",
]

[tool.coverage.run]
source = ["{self.config.package_name}"]
branch = true
omit = [
    "*/tests/*",
    "*/test_*.py",
    "*/__pycache__/*",
    "*/venv/*",
    "*/virtualenv/*",
]

[tool.coverage.report]
precision = 2
show_missing = true
skip_covered = false
fail_under = 90
exclude_lines = [
    "if __name__ == .__main__.",
    "pragma: no cover",
]

[tool.coverage.html]
directory = "htmlcov"

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = true
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_ignores = true
warn_no_return = true
strict_equality = true
strict_concatenate = true

[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false

[tool.ruff]
extend-exclude = [".claude"]  # Ruff formats the examples in Markdown files too
line-length = 88
target-version = "py311"

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "W",      # pycodestyle warnings
    "F",      # pyflakes
    "I",      # isort
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "C4",     # flake8-comprehensions
    "SIM",    # flake8-simplify
    "TCH",    # flake8-type-checking
    "RUF",    # Ruff-specific rules
]
ignore = []

[tool.ruff.lint.per-file-ignores]
"tests/**/*" = ["S101"]  # Allow assert in tests

[tool.pylint.main]
fail-under = 9.0
fail-on = ["E", "F"]  # An error always fails, whatever the score

[tool.bandit]
exclude_dirs = ["tests", "venv", "virtualenv"]
skips = ["B101"]  # Skip assert_used in tests

[tool.mutmut]
paths_to_mutate = "{self.config.package_name}/"
backup = false
runner = "python -m pytest --exitfirst --quiet --tb=no"
tests_dir = "tests/"
"""

    def _generate_typescript_dependencies(self) -> dict[str, Path]:
        """Generate TypeScript dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate package.json with dependencies and scripts
        files["package.json"] = self._write_file(
            "package.json",
            self._typescript_package_json(),
        )

        return files

    def _typescript_package_json(self) -> str:
        """Generate TypeScript package.json content.

        The StrykerJS packages back the generated scripts/mutation.sh
        gate; shipping them in devDependencies makes `npm ci` enough to
        run it, mirroring mutmut in the Python requirements-dev.txt
        (versions live-verified on the npm registry 2026-06-11:
        @stryker-mutator/core latest 9.6.1).

        Returns:
            Content for package.json with dependencies and scripts
        """
        return f"""{{
  "name": "{self.config.project_name}",
  "version": "0.1.0",
  "description": "A quality-controlled TypeScript project",
  "main": "dist/index.js",
  "types": "dist/index.d.ts",
  "scripts": {{
    "build": "tsc",
    "test": "jest",
    "test:coverage": "jest --coverage",
    "lint": "eslint . --ext .ts",
    "format": "prettier --write .",
    "format:check": "prettier --check .",
    "type-check": "tsc --noEmit"
  }},
  "keywords": [],
  "author": "Generated by SGSG",
  "license": "MIT",
  "devDependencies": {{
    "@stryker-mutator/core": "^9.6.0",
    "@stryker-mutator/jest-runner": "^9.6.0",
    "@types/jest": "^29.5.0",
    "@types/node": "^20.0.0",
    "@typescript-eslint/eslint-plugin": "^6.0.0",
    "@typescript-eslint/parser": "^6.0.0",
    "eslint": "^8.50.0",
    "jest": "^29.7.0",
    "prettier": "^3.0.0",
    "ts-jest": "^29.1.0",
    "typescript": "^5.2.0"
  }},
  "dependencies": {{}}
}}
"""

    def _generate_go_dependencies(self) -> dict[str, Path]:
        """Generate Go dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate go.mod with module name
        files["go.mod"] = self._write_file(
            "go.mod",
            self._go_mod(),
        )

        return files

    def _go_mod(self) -> str:
        """Generate Go go.mod content.

        Returns:
            Content for go.mod with module name and Go version
        """
        return f"""module github.com/user/{self.config.project_name}

go 1.21

require (
)
"""

    def _generate_rust_dependencies(self) -> dict[str, Path]:
        """Generate Rust dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate Cargo.toml with package info
        files["Cargo.toml"] = self._write_file(
            "Cargo.toml",
            self._rust_cargo_toml(),
        )

        return files

    def _rust_cargo_toml(self) -> str:
        """Generate Rust Cargo.toml content.

        Returns:
            Content for Cargo.toml with package info and dependencies
        """
        return f"""[package]
name = "{self.config.package_name}"
version = "0.1.0"
edition = "2021"
authors = ["Generated by SGSG"]
license = "MIT"
description = "A quality-controlled Rust project"

[dependencies]

[dev-dependencies]
# Add test dependencies here

[lints.clippy]
all = "warn"
pedantic = "warn"
nursery = "warn"
"""

    def _generate_java_dependencies(self) -> dict[str, Path]:
        """Generate the Maven manifest for the legacy Wear scaffold (#366).

        Emits ``pom.xml``, the build for the PURE-LOGIC half of the
        two-build split (``src/main/java`` + ``src/test/java``): JUnit 4
        tests via Surefire, the JaCoCo coverage gate, and the
        Checkstyle/PMD/SpotBugs plugins the generated CI workflow
        (``reference/ci/java.yml``) invokes. The Wear OS app module under
        ``app/`` needs the Android SDK and the androidx.wear AAR, which
        plain Maven cannot consume (the android-maven-plugin is
        unmaintained), so the APK build is deliberately NOT scaffolded —
        the pom comment and the README disclose it, mirroring the Tizen
        Studio precedent (#361).

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        files["pom.xml"] = self._write_file(
            "pom.xml",
            self._java_pom_xml(),
        )

        return files

    def _java_pom_xml(self) -> str:
        """Generate Java ``pom.xml`` content.

        Returns:
            Content for the pure-logic Maven build: JUnit 4 + Surefire,
            the JaCoCo agent/report executions with a >=90% line-coverage
            rule (configured at plugin level so the CI's standalone
            ``mvn jacoco:check`` invocation picks it up too), the
            Spotless (google-java-format), Checkstyle (google_checks),
            PMD (stock rules plus the pmd-ruleset.xml complexity
            companion), SpotBugs, and CycloneDX plugins the quality
            scripts run, and the test-scoped
            ArchUnit dependency backing the architecture test template
            (#367).
        """
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<!--
  Maven build for the PURE-LOGIC half of this project: src/main/java
  and src/test/java only. Every quality tool scripts/check-all.sh runs
  is pinned here, so a laptop, the pre-commit hooks and CI use the same
  versions.

  THE TWO BUILDS: the Wear OS app module under app/ needs the Android
  SDK and the androidx.wear AAR, which plain Maven cannot consume (the
  android-maven-plugin is unmaintained). Build the watch APK with
  Android tooling (Android Studio / Gradle) instead - this generator
  does not scaffold that build. See the README section "The two builds".
-->
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>{self.config.project_name}</artifactId>
    <version>0.1.0</version>
    <packaging>jar</packaging>

    <name>{self.config.project_name}</name>
    <description>Pure-logic build for the {self.config.project_name} \
Wear OS app</description>

    <properties>
        <maven.compiler.release>{JAVA_RELEASE}</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <!-- JUnit 4: the Android-ecosystem unit-test convention. -->
        <dependency>
            <groupId>junit</groupId>
            <artifactId>junit</artifactId>
            <version>{JUNIT4_VERSION}</version>
            <scope>test</scope>
        </dependency>
        <!-- ArchUnit backs the architecture test template parked in
             plans/architecture/ArchitectureTest.java; declared here so
             the template compiles the moment it is copied into
             src/test/java (see plans/architecture/README.md). The base
             artifact (not archunit-junit4) is deliberate: the template
             uses plain @Test methods with explicit ClassFileImporter
             calls, so the JUnit-runner integration adds nothing. -->
        <dependency>
            <groupId>com.tngtech.archunit</groupId>
            <artifactId>archunit</artifactId>
            <version>{ARCHUNIT_VERSION}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>{MAVEN_COMPILER_PLUGIN_VERSION}</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>{SUREFIRE_VERSION}</version>
            </plugin>
            <!-- Coverage gate: the plugin-level rules configuration is
                 the single home of the >=90% bound; `mvn verify`
                 enforces it. -->
            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>{JACOCO_VERSION}</version>
                <configuration>
                    <rules>
                        <rule>
                            <element>BUNDLE</element>
                            <limits>
                                <limit>
                                    <counter>LINE</counter>
                                    <value>COVEREDRATIO</value>
                                    <minimum>0.90</minimum>
                                </limit>
                            </limits>
                        </rule>
                    </rules>
                </configuration>
                <executions>
                    <execution>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>report</id>
                        <phase>test</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>check</id>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
            <!-- Formatting gate: google-java-format, pinned. Checked by
                 `mvn spotless:check`, fixed by `mvn spotless:apply`. -->
            <plugin>
                <groupId>com.diffplug.spotless</groupId>
                <artifactId>spotless-maven-plugin</artifactId>
                <version>{SPOTLESS_PLUGIN_VERSION}</version>
                <configuration>
                    <java>
                        <includes>
                            <include>src/**/*.java</include>
                            <include>app/src/**/*.java</include>
                            <include>plans/**/*.java</include>
                        </includes>
                        <googleJavaFormat>
                            <version>{GOOGLE_JAVA_FORMAT_VERSION}</version>
                        </googleJavaFormat>
                    </java>
                </configuration>
            </plugin>
            <!-- google_checks reports everything as a warning, and the
                 goal only fails on errors by default, so the severity
                 has to be lowered for this to be a gate at all. -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>{CHECKSTYLE_PLUGIN_VERSION}</version>
                <configuration>
                    <configLocation>google_checks.xml</configLocation>
                    <violationSeverity>warning</violationSeverity>
                    <includeTestSourceDirectory>true</includeTestSourceDirectory>
                </configuration>
                <dependencies>
                    <dependency>
                        <groupId>com.puppycrawl.tools</groupId>
                        <artifactId>checkstyle</artifactId>
                        <version>{CHECKSTYLE_VERSION}</version>
                    </dependency>
                </dependencies>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-pmd-plugin</artifactId>
                <version>{PMD_PLUGIN_VERSION}</version>
                <configuration>
                    <rulesets>
                        <!-- PMD's bundled baseline rules. The leading
                             slash is the path inside the pmd-java jar. -->
                        <ruleset>/rulesets/java/quickstart.xml</ruleset>
                        <!-- Companion at the project root (written by the
                             scripts generator): the SINGLE home of the
                             cyclomatic-complexity <= 10 gate, shared by
                             scripts/lint.sh, the pre-commit PMD hook, and
                             CI. -->
                        <ruleset>pmd-ruleset.xml</ruleset>
                    </rulesets>
                </configuration>
            </plugin>
            <!-- Declared so `mvn spotbugs:check` resolves: the
                 com.github.spotbugs plugin group is not in Maven's
                 default plugin-prefix search path. NOTE: spotbugs:check
                 silently skips without compiled classes - run
                 `mvn compile spotbugs:check` (scripts/security.sh and
                 the pre-commit hook do). -->
            <plugin>
                <groupId>com.github.spotbugs</groupId>
                <artifactId>spotbugs-maven-plugin</artifactId>
                <version>{SPOTBUGS_PLUGIN_VERSION}</version>
            </plugin>
            <!-- Writes target/bom.json, the resolved dependency list
                 (test scope included) that scripts/security.sh scans
                 with osv-scanner. -->
            <plugin>
                <groupId>org.cyclonedx</groupId>
                <artifactId>cyclonedx-maven-plugin</artifactId>
                <version>{CYCLONEDX_PLUGIN_VERSION}</version>
                <configuration>
                    <includeTestScope>true</includeTestScope>
                    <outputFormat>json</outputFormat>
                    <skipNotDeployed>false</skipNotDeployed>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
"""

    def _generate_csharp_dependencies(self) -> dict[str, Path]:
        """Generate C# dependency files.

        Emits the single SDK-style ``.csproj`` that owns the generated
        project's quality policy (#370): the xUnit test stack, the
        Coverlet coverage gate (the >=90% bound lives here — the
        Kover/JaCoCo manifest-owned precedent), the Roslyn analyzer
        configuration (warnings-as-errors), the ``CodeMetricsConfig.txt``
        wiring behind the CA1502 complexity ceiling, the NetArchTest
        dependency backing the architecture template, and the
        SecurityCodeScan analyzer.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate .csproj file
        csproj_filename = f"{self.config.project_name}.csproj"
        files[csproj_filename] = self._write_file(
            csproj_filename,
            self._csharp_csproj(),
        )

        # Same SDK line on every machine: a runner or laptop with a newer
        # major installed would otherwise apply that major's analyzers.
        files["global.json"] = self._write_file(
            "global.json",
            f"""{{
  "sdk": {{
    "version": "{DOTNET_SDK_VERSION}",
    "rollForward": "latestFeature"
  }}
}}
""",
        )

        return files

    def _csharp_csproj(self) -> str:
        """Generate C# .csproj content.

        Returns:
            Content for .csproj with project settings, the quality
            gates the manifest owns, and pinned NuGet dependencies
        """
        return f"""<Project Sdk="Microsoft.NET.Sdk">

  <!--
    Single-project layout: src/ (the application) and tests/ (the
    xUnit suite) compile into ONE assembly via the SDK's default
    globbing, so the test packages below sit next to the app code and
    `dotnet test` runs the whole project. The parked NetArchTest
    template (plans/architecture/ArchitectureTest.cs) also compiles
    into this assembly once copied into tests/.
  -->

  <PropertyGroup>
    <TargetFramework>net{DOTNET_VERSION}</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>

    <!-- The app has its own Main. Without this the test SDK generates a
         second one into the same assembly and the build stops with
         CS0017 (more than one entry point). -->
    <GenerateProgramFile>false</GenerateProgramFile>

    <!-- Roslyn analyzer gate (#370): the SDK analyzers run in every
         build and TreatWarningsAsErrors makes each `dotnet build`
         (pre-commit hook, scripts/lint.sh, CI) a failing lint gate.
         This PropertyGroup is the single home of that policy; nothing
         restates the flag on a command line. -->
    <EnableNETAnalyzers>true</EnableNETAnalyzers>
    <AnalysisLevel>latest</AnalysisLevel>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>

    <!-- Coverlet coverage gate (#370): the >=90% line bound lives
         HERE and only here. scripts/test.sh (coverage mode) and CI
         pass /p:CollectCoverage=true to activate it and never restate
         the number. coverlet.msbuild hooks the test task itself, so a
         failing bound fails `dotnet test` directly. -->
    <Threshold>90</Threshold>
    <ThresholdType>line</ThresholdType>
    <ThresholdStat>total</ThresholdStat>
    <!-- App and tests share one assembly, which Coverlet skips by default
         as "the test assembly", leaving nothing measured. Include it, and
         leave out the tests themselves so only app code counts. -->
    <IncludeTestAssembly>true</IncludeTestAssembly>
    <ExcludeByFile>**/tests/**/*.cs</ExcludeByFile>
    <CoverletOutputFormat>opencover</CoverletOutputFormat>
    <CoverletOutput>TestResults/</CoverletOutput>
  </PropertyGroup>

  <ItemGroup>
    <!-- plans/ holds a template to copy into tests/. Compiling it in place
         too would define its classes twice once it is copied. -->
    <Compile Remove="plans/**" />
  </ItemGroup>

  <ItemGroup>
    <!-- Threshold home for the CA1502 cyclomatic-complexity ceiling
         (<=10). The .NET SDK metrics analyzers only read the bound
         from an AdditionalFiles entry named exactly
         CodeMetricsConfig.txt; the file itself is written at the
         project root by the scripts generator (the pmd-ruleset.xml
         companion split), and .editorconfig switches CA1502 on. -->
    <AdditionalFiles Include="CodeMetricsConfig.txt" />
  </ItemGroup>

  <ItemGroup>
    <PackageReference Include="xunit" Version="{XUNIT_VERSION}" />
    <PackageReference Include="xunit.runner.visualstudio" \
Version="{XUNIT_RUNNER_VERSION}">
      <IncludeAssets>runtime; build; native; contentfiles; analyzers</IncludeAssets>
      <PrivateAssets>all</PrivateAssets>
    </PackageReference>
    <PackageReference Include="Microsoft.NET.Test.Sdk" Version="{TEST_SDK_VERSION}" />

    <!-- Coverage engine behind the manifest-owned threshold above
         (build-time assets only, never a runtime dependency). -->
    <PackageReference Include="coverlet.msbuild" \
Version="{COVERLET_MSBUILD_VERSION}">
      <IncludeAssets>runtime; build; native; contentfiles; analyzers; \
buildtransitive</IncludeAssets>
      <PrivateAssets>all</PrivateAssets>
    </PackageReference>

    <!-- Backs plans/architecture/ArchitectureTest.cs (the ArchUnit/
         Konsist manifest-touch precedent): declared here so the
         parked template compiles as soon as it is copied into
         tests/. -->
    <PackageReference Include="NetArchTest.Rules" \
Version="{NETARCHTEST_RULES_VERSION}" />

    <!-- Source-level security analysis as a Roslyn analyzer: SQL
         injection, XSS, weak crypto, and friends fail the build via
         TreatWarningsAsErrors. Dependency CVE scanning is separate
         (scripts/security.sh runs the vulnerable-package listing). -->
    <PackageReference Include="SecurityCodeScan.VS2019" \
Version="{SECURITY_CODE_SCAN_VERSION}">
      <PrivateAssets>all</PrivateAssets>
    </PackageReference>
  </ItemGroup>

</Project>
"""

    def _generate_ruby_dependencies(self) -> dict[str, Path]:
        """Generate Ruby dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate Gemfile
        files["Gemfile"] = self._write_file(
            "Gemfile",
            self._ruby_gemfile(),
        )

        return files

    def _ruby_gemfile(self) -> str:
        """Generate Ruby Gemfile content.

        Delegates to the shared
        :func:`~start_green_stay_green.utils.ruby.ruby_gemfile` helper
        so the structure and dependencies generators emit an identical
        manifest from one source of truth (#373) — before #373 the two
        emitted diverging Gemfiles with stale, unpinned tool lines.

        Returns:
            Content for Gemfile with gem dependencies
        """
        return ruby_gemfile()

    def _generate_swift_dependencies(self) -> dict[str, Path]:
        """Generate Swift dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Generate the Swift Package Manager manifest
        files["Package.swift"] = self._write_file(
            "Package.swift",
            self._swift_package_swift(),
        )

        return files

    def _swift_package_swift(self) -> str:
        """Generate the Swift Package Manager manifest for watchOS.

        Delegates to the shared :func:`~start_green_stay_green.utils.swift.\
package_swift` helper so the structure and dependency generators emit an
        identical manifest from one source of truth.

        Returns:
            Content for ``Package.swift`` declaring a watchOS app target
        """
        return package_swift(self.config.package_name)

    def _generate_kotlin_dependencies(self) -> dict[str, Path]:
        """Generate the Gradle (Kotlin DSL) manifests for Wear OS (#356).

        Emits ``settings.gradle.kts``, the root ``build.gradle.kts``,
        ``gradle.properties``, and the ``app`` module's
        ``build.gradle.kts`` with Jetpack Compose for Wear OS
        dependencies. The Gradle wrapper (``gradlew`` and its jar) is
        deliberately NOT generated — it is a binary artifact; the
        settings file and README direct users to run ``gradle wrapper``
        once instead.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        files["settings.gradle.kts"] = self._write_file(
            "settings.gradle.kts",
            self._kotlin_settings_gradle_kts(),
        )
        files["build.gradle.kts"] = self._write_file(
            "build.gradle.kts",
            self._kotlin_root_build_gradle_kts(),
        )
        files["gradle.properties"] = self._write_file(
            "gradle.properties",
            self._kotlin_gradle_properties(),
        )

        # The app module's manifest lives under app/.
        (self.output_dir / "app").mkdir(parents=True, exist_ok=True)
        files["app/build.gradle.kts"] = self._write_file(
            "app/build.gradle.kts",
            self._kotlin_app_build_gradle_kts(),
        )

        return files

    def _kotlin_settings_gradle_kts(self) -> str:
        """Generate ``settings.gradle.kts`` for the Wear OS project.

        Returns:
            Settings script declaring plugin/dependency repositories, the
            root project name, and the ``:app`` module. Includes an honest
            note that the Gradle wrapper binary is not generated.
        """
        project = self.config.project_name
        return f"""// Gradle (Kotlin DSL) settings for the {project} Wear OS project.
//
// NOTE: the Gradle wrapper (gradlew, gradle/wrapper/gradle-wrapper.jar)
// is NOT generated — binary artifacts do not belong in a generator.
// With a local Gradle install, create it once via:
//   gradle wrapper --gradle-version {GRADLE_WRAPPER_VERSION}
pluginManagement {{
    repositories {{
        google()
        mavenCentral()
        gradlePluginPortal()
    }}
}}

dependencyResolutionManagement {{
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {{
        google()
        mavenCentral()
    }}
}}

rootProject.name = "{self.config.project_name}"
include(":app")
"""

    def _kotlin_root_build_gradle_kts(self) -> str:
        """Generate the root ``build.gradle.kts``.

        Returns:
            Root build script pinning the Android Gradle Plugin (which
            compiles Kotlin itself since AGP 9), the Compose compiler
            plugin (whose version sets the Kotlin version), the Kover
            coverage plugin, and the ktlint and detekt tasks.
        """
        return f"""// Root Gradle build: pins plugin and tool versions for all modules.
plugins {{
    id("com.android.application") version "{AGP_VERSION}" apply false
    // AGP compiles Kotlin itself; this plugin's version sets which Kotlin.
    id("org.jetbrains.kotlin.plugin.compose") version "{KOTLIN_VERSION}" apply false
    // Kover: Kotlin-native code coverage (run: scripts/test.sh --coverage).
    id("org.jetbrains.kotlinx.kover") version "{KOVER_VERSION}" apply false
}}

// ktlint and detekt come from Maven Central at pinned versions, so there
// is nothing to install and CI runs exactly what you run.
val ktlint: Configuration by configurations.creating
val detekt: Configuration by configurations.creating

dependencies {{
    ktlint("com.pinterest.ktlint:ktlint-cli:{KTLINT_VERSION}") {{
        attributes {{
            attribute(Bundling.BUNDLING_ATTRIBUTE, objects.named(Bundling.EXTERNAL))
        }}
    }}
    detekt("io.gitlab.arturbosch.detekt:detekt-cli:{DETEKT_VERSION}")
}}

val ktlintGlobs = listOf("**/*.kt", "**/*.kts", "!**/build/**")

tasks.register<JavaExec>("ktlintCheck") {{
    description = "Checks Kotlin formatting."
    group = "verification"
    classpath = ktlint
    mainClass = "com.pinterest.ktlint.Main"
    args(ktlintGlobs)
}}

tasks.register<JavaExec>("ktlintFormat") {{
    description = "Fixes Kotlin formatting."
    group = "formatting"
    classpath = ktlint
    mainClass = "com.pinterest.ktlint.Main"
    jvmArgs("--add-opens=java.base/java.lang=ALL-UNNAMED")
    args(listOf("--format") + ktlintGlobs)
}}

tasks.register<JavaExec>("detekt") {{
    description = "Runs static analysis, complexity gate included."
    group = "verification"
    classpath = detekt
    mainClass = "io.gitlab.arturbosch.detekt.cli.Main"
    args("--input", "app/src", "--config", "detekt.yml", "--build-upon-default-config")
}}
"""

    def _kotlin_gradle_properties(self) -> str:
        """Generate ``gradle.properties``.

        Returns:
            Project-wide Gradle settings: AndroidX opt-in (required by
            Compose), JVM memory, and the official Kotlin code style.
        """
        return """# Project-wide Gradle settings for the Wear OS app.
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
# AndroidX is required by Jetpack Compose.
android.useAndroidX=true
kotlin.code.style=official
"""

    def _kotlin_app_build_gradle_kts(self) -> str:
        """Generate the ``app`` module's ``build.gradle.kts``.

        Returns:
            Android application module configured for Wear OS: minSdk 30
            (Wear OS 3, the Galaxy Watch 4+ baseline), Compose enabled,
            Jetpack Compose for Wear OS dependencies, a JUnit
            ``testImplementation`` so ``testDebugUnitTest`` runs the
            generated unit-test scaffold, the Kover coverage gate
            (>=90% on the debug variant, run by ``scripts/test.sh
            --coverage``), and the Konsist dependency backing the
            generated architecture test (#357).
        """
        namespace = android_package(self.config.package_name)
        lint_fixes = "\n".join(f'        "{fix}",' for fix in LINT_TOOL_FIXES)
        return f"""// Android application module for the Wear OS app.
plugins {{
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlinx.kover")
}}

android {{
    namespace = "{namespace}"
    compileSdk {{
        version = release({COMPILE_SDK}) {{ minorApiLevel = {COMPILE_SDK_MINOR} }}
    }}

    defaultConfig {{
        applicationId = "{namespace}"
        // Wear OS 3 (Galaxy Watch 4+) baseline.
        minSdk = 30
        targetSdk = {TARGET_SDK}
        versionCode = 1
        versionName = "0.1.0"
    }}

    buildFeatures {{
        compose = true
    }}

    compileOptions {{
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }}

    testOptions {{
        // Robolectric needs the merged resources to start the activity.
        unitTests.isIncludeAndroidResources = true
    }}
}}

// Records the versions every configuration resolves to, for the CVE scan
// in scripts/security.sh. Lenient: a record, not a pin that could fail a
// build after a dependency bump.
dependencyLocking {{
    lockAllConfigurations()
    lockMode = LockMode.LENIENT
    lockFile = layout.buildDirectory.file("gradle.lockfile")
}}

// Android lint's own classpath asks for versions with known CVEs. These
// are build tools and never ship in the app.
configurations.matching {{ it.name == "androidLintTool" }}.configureEach {{
    resolutionStrategy.force(
{lint_fixes}
    )
}}

// Coverage gate: scripts/test.sh --coverage runs koverVerifyDebug, which
// fails the build when debug-variant line coverage drops below 90%. This
// block is the single source of truth for the bound.
kover {{
    reports {{
        variant("debug") {{
            verify {{
                rule {{
                    minBound(90)
                }}
            }}
        }}
    }}
}}

dependencies {{
    implementation(platform("androidx.compose:compose-bom:{COMPOSE_BOM_VERSION}"))
    implementation("androidx.activity:activity-compose:{ACTIVITY_COMPOSE_VERSION}")

    // Jetpack Compose for Wear OS (androidx.wear.compose).
    implementation("androidx.wear.compose:compose-material:{WEAR_COMPOSE_VERSION}")
    implementation("androidx.wear.compose:compose-foundation:{WEAR_COMPOSE_VERSION}")

    // JUnit scaffold for the unit tests (run: scripts/test.sh). Robolectric
    // runs the Compose UI test on the JVM, with no emulator.
    testImplementation("junit:junit:{JUNIT_VERSION}")
    testImplementation("org.robolectric:robolectric:{ROBOLECTRIC_VERSION}")
    testImplementation(platform("androidx.compose:compose-bom:{COMPOSE_BOM_VERSION}"))
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")

    // Konsist backs the generated architecture test: copy
    // plans/architecture/ArchitectureTest.kt into app/src/test/kotlin/
    // and it compiles with no further dependency edits.
    testImplementation("com.lemonappdev:konsist:{KONSIST_VERSION}")
}}
"""

    def _generate_cpp_dependencies(self) -> dict[str, Path]:
        """Generate the CMake + Conan manifests for the Tizen scaffold (#361).

        Emits ``CMakeLists.txt`` (pure-logic library + Catch2 test target,
        buildable WITHOUT Tizen Studio) and ``conanfile.txt`` (Catch2 via
        Conan 2). ``conanfile.txt`` is used rather than ``conanfile.py``
        because the scaffold needs only a static requires/generators list
        — no custom packaging logic — and the txt form is the simpler,
        declarative option. The ``.tpk`` packaging path (Tizen Studio CLI)
        is deliberately NOT generated; both manifests and the README
        disclose it.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        files["CMakeLists.txt"] = self._write_file(
            "CMakeLists.txt",
            self._cpp_cmakelists(),
        )
        files["conanfile.txt"] = self._write_file(
            "conanfile.txt",
            self._cpp_conanfile_txt(),
        )

        return files

    def _cpp_cmakelists(self) -> str:
        """Generate ``CMakeLists.txt`` for the Tizen watch-app scaffold.

        Returns:
            CMake build covering the pure-logic ``greeting`` library and
            its Catch2 test target only. ``src/main.cpp`` (the Tizen
            watch_app + EFL entry point) is deliberately excluded: it
            needs the Tizen native SDK, and ``.tpk`` packaging is done by
            the Tizen Studio CLI, which the generator can neither create
            nor install. That split is what keeps the unit tests runnable
            on any host with CMake + Conan.
        """
        project = cpp_identifier(self.config.package_name)
        return f"""# CMake build for the {self.config.project_name} Tizen watch app.
#
# Scope: ONLY the pure-logic library and its Catch2 unit tests. The Tizen
# watch-app entry point (src/main.cpp) needs the Tizen native SDK headers
# and the .tpk package is produced by the Tizen Studio CLI
# (tizen build-native / tizen package), which cannot be generated or
# installed by this scaffold — see the README. This split keeps the unit
# tests buildable on any host with CMake + Conan, no Tizen Studio needed:
#
#   conan install . --output-folder=build --build=missing
#   cmake -B build -S . \\
#       -DCMAKE_TOOLCHAIN_FILE=build/conan_toolchain.cmake \\
#       -DCMAKE_BUILD_TYPE=Release
#   cmake --build build
#   ctest --test-dir build
cmake_minimum_required(VERSION {CMAKE_MINIMUM_VERSION})
project({project} VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD {CPP_STANDARD})
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Export build/compile_commands.json for clang-tidy: scripts/lint.sh and
# the pre-commit clang-tidy hook both read it (-p build).
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

# Coverage instrumentation for scripts/test.sh --coverage (the >=90%
# line-coverage gate lives in that script). OFF by default so plain
# builds stay uninstrumented.
option(ENABLE_COVERAGE "Instrument the build for gcov/lcov coverage" OFF)

# Pure greeting logic: no Tizen dependencies (src/greeting.cpp + inc/).
# Renaming the source file requires updating both 'greeting' references
# below (and the target_link_libraries in the test target).
add_library(greeting src/greeting.cpp)
target_include_directories(greeting PUBLIC inc)

if(ENABLE_COVERAGE)
    # --coverage = -fprofile-arcs -ftest-coverage on both gcc and clang.
    # PUBLIC so consumers (greeting_tests) also compile and link with the
    # gcov runtime; .gcda data then lands under build/ for lcov.
    target_compile_options(greeting PUBLIC --coverage -O0 -g)
    target_link_options(greeting PUBLIC --coverage)
endif()

# Catch2 unit tests (dependency managed by Conan, see conanfile.txt).
include(CTest)
if(BUILD_TESTING)
    find_package(Catch2 3 REQUIRED)
    add_executable(greeting_tests tests/test_greeting.cpp)
    target_link_libraries(greeting_tests PRIVATE greeting Catch2::Catch2WithMain)
    include(Catch)
    catch_discover_tests(greeting_tests)
endif()
"""

    def _cpp_conanfile_txt(self) -> str:
        """Generate ``conanfile.txt`` for the Tizen watch-app scaffold.

        Returns:
            Conan 2 manifest pinning Catch2 (the test framework) and the
            CMakeDeps/CMakeToolchain generators that the documented CMake
            invocation consumes. Only the host-buildable test dependency
            is listed: the Tizen native SDK is provided by Tizen Studio,
            not by Conan.
        """
        return f"""# Conan 2 manifest for {self.config.project_name}.
# Catch2 backs the unit-test scaffold (tests/test_greeting.cpp); the
# Tizen native SDK is provided by Tizen Studio, not by Conan.
[requires]
catch2/{CATCH2_VERSION}

[generators]
CMakeDeps
CMakeToolchain
"""
