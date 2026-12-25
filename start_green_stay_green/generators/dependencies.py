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
from start_green_stay_green.utils.go import go_mod
from start_green_stay_green.utils.java import ARCHUNIT_VERSION
from start_green_stay_green.utils.java import CHECKSTYLE_PLUGIN_VERSION
from start_green_stay_green.utils.java import CHECKSTYLE_VERSION
from start_green_stay_green.utils.java import CYCLONEDX_PLUGIN_VERSION
from start_green_stay_green.utils.java import GOOGLE_JAVA_FORMAT_VERSION
from start_green_stay_green.utils.java import JACOCO_VERSION
from start_green_stay_green.utils.java import JAVA_RELEASE
from start_green_stay_green.utils.java import JUNIT4_VERSION
from start_green_stay_green.utils.java import MAVEN_CENTRAL_MIRROR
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
from start_green_stay_green.utils.licensing import MANIFEST_LICENSE
from start_green_stay_green.utils.licensing import NO_LICENSE
from start_green_stay_green.utils.licensing import ProjectLicense
from start_green_stay_green.utils.manifests import MANIFEST_PROJECT_NAME
from start_green_stay_green.utils.manifests import read_manifest
from start_green_stay_green.utils.ruby import ruby_gemfile
from start_green_stay_green.utils.rust import cargo_toml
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
        project_license: The license a manifest may name, or none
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

        # The pinned dev tools and the lock compiled from them
        for filename in ("requirements-dev.in", "requirements-dev.txt"):
            files[filename] = self._write_file(
                filename,
                read_manifest("python", filename),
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

    def _python_license_fields(self) -> str:
        """Return pyproject.toml's license lines, or nothing without a license."""
        spdx_id = self.config.project_license.spdx_id
        if spdx_id is None:
            return ""
        return f'license = "{spdx_id}"\nlicense-files = ["LICENSE"]\n'

    def _python_requirements_txt(self) -> str:
        """Generate Python requirements.txt content.

        Returns:
            Content for requirements.txt (empty for Hello World starter)
        """
        return """# Runtime dependencies
# Add your production dependencies here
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
{self._python_license_fields()}dynamic = ["dependencies", "optional-dependencies"]
authors = [
    {{ name = "Generated by SGSG" }}
]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
]

[build-system]
requires = ["setuptools>=77.0"]
build-backend = "setuptools.build_meta"

# Name the package: setuptools' guess also finds plans/ and refuses to build
[tool.setuptools.packages.find]
include = ["{self.config.package_name}*"]

# The requirements files are the only place versions are written
[tool.setuptools.dynamic]
dependencies = {{ file = ["requirements.txt"] }}
optional-dependencies.dev = {{ file = ["requirements-dev.txt"] }}

[tool.black]
line-length = 88
target-version = ["py311", "py312", "py313"]
include = '\\.pyi?$'
# Files that came with the project's tooling, not code of this project
extend-exclude = '^/(\\.claude/|scripts/collect_metrics\\.py$)'

[tool.isort]
profile = "black"
extend_skip = [".claude", "scripts/collect_metrics.py"]
line_length = 88
multi_line_output = 3
include_trailing_comma = true
force_grid_wrap = 0
use_parentheses = true
ensure_newline_before_comments = true

[tool.pytest.ini_options]
minversion = "9.0"
asyncio_default_fixture_loop_scope = "function"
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
extra_checks = true

[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false

[tool.vulture]
paths = ["{self.config.package_name}", "tests"]
min_confidence = 80

[tool.ruff]
line-length = 88
target-version = "py311"
extend-exclude = [".claude", "scripts/collect_metrics.py"]

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "W",      # pycodestyle warnings
    "F",      # pyflakes
    "N",      # pep8-naming
    "UP",     # pyupgrade
    "B",      # flake8-bugbear
    "S",      # flake8-bandit
    "C4",     # flake8-comprehensions
    "SIM",    # flake8-simplify
    "TC",     # flake8-type-checking
    "TRY",    # tryceratops
    "FURB",   # refurb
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
# --no-cov: a change that only lowers coverage must not count as caught.
runner = "python -m pytest --exitfirst --quiet --tb=no --no-cov"
tests_dir = "tests/"
"""

    def _generate_typescript_dependencies(self) -> dict[str, Path]:
        """Generate TypeScript dependency files.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # package.json and the lockfile `npm ci` installs from
        for filename in ("package.json", "package-lock.json"):
            files[filename] = self._write_file(
                filename,
                self._typescript_manifest(filename),
            )

        return files

    def _typescript_manifest(self, filename: str) -> str:
        """Return a stored npm manifest carrying this project's name and license.

        Args:
            filename: ``package.json`` or ``package-lock.json``.

        Returns:
            The manifest with the project's name and license filled in.
        """
        named = read_manifest("typescript", filename).replace(
            f'"name": "{MANIFEST_PROJECT_NAME}"',
            f'"name": "{self.config.project_name.lower()}"',
        )
        return named.replace(
            f'"license": "{MANIFEST_LICENSE}"',
            f'"license": "{self.config.project_license.npm_name}"',
        )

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
        return go_mod(self.config.package_name)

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
        return cargo_toml(self.config.project_name, self.config.project_license)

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

    <!-- Maven Central turns busy networks away (HTTP 429), and GitHub's
         shared runners are one. Maven asks Google's copy first, then
         Central, which every pom has built in, for files the copy
         doesn't have yet. -->
    <repositories>
        <repository>
            <id>google-maven-central</id>
            <url>{MAVEN_CENTRAL_MIRROR}</url>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </repository>
    </repositories>
    <pluginRepositories>
        <pluginRepository>
            <id>google-maven-central</id>
            <url>{MAVEN_CENTRAL_MIRROR}</url>
            <snapshots>
                <enabled>false</enabled>
            </snapshots>
        </pluginRepository>
    </pluginRepositories>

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
                    <!-- Name each violation, not only how many there are. -->
                    <printFailingErrors>true</printFailingErrors>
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

        # Generate Gemfile.lock, so every machine installs the same gems
        files["Gemfile.lock"] = self._write_file(
            "Gemfile.lock",
            read_manifest("ruby", "Gemfile.lock"),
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
//
// Maven Central turns busy networks away (HTTP 429), and GitHub's shared
// runners are one. Google's copy comes first, so a build asks Central only
// for files the copy doesn't have yet.
pluginManagement {{
    repositories {{
        google()
        maven("{MAVEN_CENTRAL_MIRROR}")
        mavenCentral()
        gradlePluginPortal()
    }}
}}

dependencyResolutionManagement {{
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {{
        google()
        maven("{MAVEN_CENTRAL_MIRROR}")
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
        // It downloads Android itself, past the repositories in
        // settings.gradle.kts, so it needs the address of Google's copy.
        unitTests.all {{
            it.systemProperty(
                "robolectric.dependency.repo.url",
                "{MAVEN_CENTRAL_MIRROR}",
            )
        }}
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
