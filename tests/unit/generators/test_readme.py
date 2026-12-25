"""Unit tests for README Generator."""

import json
from pathlib import Path
import re
import tempfile

import pytest

from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES
from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.readme import ReadmeConfig
from start_green_stay_green.generators.readme import ReadmeGenerator
from start_green_stay_green.utils.assets import ASSET_ROOT

# Expected commands that should appear in README per language
EXPECTED_COMMANDS: dict[str, list[str]] = {
    "python": ["pip install", "pytest"],
    "typescript": ["npm ci", "npm test"],
    "go": ["go mod download", "./scripts/check-all.sh"],
    "rust": ["rustup toolchain install", "./scripts/check-all.sh"],
    "java": ["mvn test", "mvn clean verify"],
    "csharp": ["dotnet build", "dotnet test"],
    "ruby": ["bundle install", "rspec"],
    "swift": ["swift build", "swift test"],
    "kotlin": ["gradle assembleDebug", "gradle testDebugUnitTest"],
    "cpp": ["cmake --build build", "ctest --test-dir build"],
}


class TestReadmeGeneratorInitialization:
    """Test ReadmeGenerator initialization and basic instantiation."""

    def test_generator_can_be_instantiated(self) -> None:
        """Test ReadmeGenerator can be created with config."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            assert generator is not None
            assert isinstance(generator, ReadmeGenerator)

    def test_generator_has_generate_method(self) -> None:
        """Test generator has generate method."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            assert hasattr(generator, "generate")
            assert callable(generator.generate)


class TestReadmeGeneration:
    """Test README.md generation."""

    def test_generate_creates_readme(self) -> None:
        """Test generate creates README.md file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "README.md" in files
            readme_path = files["README.md"]
            assert readme_path.exists()
            assert readme_path.is_file()

    def test_readme_has_project_title(self) -> None:
        """Test README.md contains project title."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have title with project name
            assert "# test-project" in content or "# Test Project" in content

    def test_readme_has_description(self) -> None:
        """Test README.md contains description."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have description section
            assert "## Description" in content or "description" in content.lower()

    def test_readme_has_installation_section(self) -> None:
        """Test README.md contains installation instructions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have installation section
            assert "## Installation" in content or "install" in content.lower()

    def test_readme_has_usage_section(self) -> None:
        """Test README.md contains usage/quickstart."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have usage section
            assert (
                "## Usage" in content
                or "## Quickstart" in content
                or "usage" in content.lower()
            )

    def test_readme_has_development_section(self) -> None:
        """Test README.md contains development/quality tools section."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have development section
            assert "## Development" in content or "quality" in content.lower()

    def test_readme_mentions_quality_tools(self) -> None:
        """Test README.md mentions quality control tools."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should mention at least some quality tools
            assert (
                "pytest" in content.lower()
                or "ruff" in content.lower()
                or "quality" in content.lower()
            )

    def test_readme_has_license(self) -> None:
        """Test README.md contains license information."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            readme_path = files["README.md"]
            content = readme_path.read_text()

            # Should have license section
            assert "## License" in content or "license" in content.lower()


class TestReadmeConfigValidation:
    """Test ReadmeConfig validation."""

    def test_config_requires_project_name(self) -> None:
        """Test config validates project_name is provided."""
        with pytest.raises((TypeError, ValueError)):
            ReadmeConfig(
                project_name="",  # Empty string
                language="python",
                package_name="test",
            )

    def test_config_requires_language(self) -> None:
        """Test config validates language is provided."""
        with pytest.raises((TypeError, ValueError)):
            ReadmeConfig(
                project_name="test",
                language="",  # Empty string
                package_name="test",
            )

    def test_config_requires_package_name(self) -> None:
        """Test config validates package_name is provided."""
        with pytest.raises((TypeError, ValueError)):
            ReadmeConfig(
                project_name="test",
                language="python",
                package_name="",  # Empty string
            )


class TestUnsupportedLanguage:
    """Test error handling for unsupported languages."""

    def test_unsupported_language_raises_error(self) -> None:
        """Test that unsupported language raises ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="brainfuck",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)

            with pytest.raises(ValueError, match="Unsupported language"):
                generator.generate()


class TestMultiLanguageReadme:
    """Test README generation for all supported languages."""

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_generate_creates_readme(self, lang: str) -> None:
        """Test generate creates README.md for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "README.md" in files
            readme_path = files["README.md"]
            assert readme_path.exists()

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_readme_contains_project_name(self, lang: str) -> None:
        """Test README contains project name for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "test-project" in content

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_readme_contains_language_commands(self, lang: str) -> None:
        """Test README contains language-specific commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            expected = EXPECTED_COMMANDS[lang]
            for cmd in expected:
                assert (
                    cmd in content
                ), f"Expected command '{cmd}' not in README for {lang}"

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_readme_has_installation_section(self, lang: str) -> None:
        """Test README has installation section for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "## Installation" in content or "install" in content.lower()

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_readme_has_license_section(self, lang: str) -> None:
        """Test README has license section for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "License" in content


class TestSwiftReadme:
    """Test Swift-specific README content."""

    def test_swift_readme_mentions_watchos(self) -> None:
        """Test Swift README documents the watchOS / Apple Watch target."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "watchOS" in content
            assert "SwiftUI" in content

    def test_swift_readme_mentions_spm(self) -> None:
        """Test Swift README documents Swift Package Manager usage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "swift build" in content
            assert "swift test" in content
            assert "Package.swift" in content

    def test_swift_readme_only_checkmarks_generated_features(self) -> None:
        """Swift README ✅-marks the full generated pipeline.

        After #352 the quality toolchain (SwiftLint, swift-format,
        pre-commit hooks, quality scripts) IS generated, and after #353
        the CI pipeline is too — every one of them must carry a
        checkmark.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()

            assert "- ✅" in content
            assert "Swift Package Manager manifest" in content
            wired = ("SwiftLint", "swift-format", "Pre-commit hooks", "CI/CD pipeline")
            for feature in wired:
                assert any(
                    "✅" in line and feature in line for line in content.splitlines()
                ), f"README must advertise wired feature: {feature}"

    def test_swift_readme_advertises_generated_ci_pipeline(self) -> None:
        """The CI pipeline (#353) is generated — no 'Planned' disclosure left.

        The Swift README kept its truthful 'Planned / coming soon' CI
        disclosure after #353 actually started generating
        .github/workflows/ci.yml — stale ever since. Fixed alongside the
        identical C/C++ flip (#365): the README must document the real
        pipeline (check-all.sh and pre-commit on a macOS runner) and
        drop the planned section.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "Planned / coming soon" not in content
            assert ".github/workflows/ci.yml" in content
            assert "macOS" in content

    def test_swift_readme_instructs_pre_commit_install(self) -> None:
        """README tells users to install the now-generated pre-commit hooks.

        Inverted from the #351 foundation scaffold: #352 wires a Swift
        .pre-commit-config.yaml, so the README must document installing it.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "pre-commit install" in content

    def test_swift_readme_documents_quality_tool_installs(self) -> None:
        """README documents installing the brew-distributed quality tools."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ReadmeConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = ReadmeGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["README.md"].read_text()
            assert "brew install swiftlint osv-scanner periphery" in content


class TestKotlinReadme:
    """Test Kotlin-specific README content (#356)."""

    @staticmethod
    def _readme_content(tmpdir: str) -> str:
        """Generate the kotlin README and return its text.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            The rendered README.md content.
        """
        config = ReadmeConfig(
            project_name="test-project",
            language="kotlin",
            package_name="test_project",
        )
        files = ReadmeGenerator(Path(tmpdir), config).generate()
        readme_path: Path = files["README.md"]
        return readme_path.read_text()

    def test_kotlin_readme_mentions_wear_os_and_compose(self) -> None:
        """Kotlin README documents the Wear OS / Compose target."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Wear OS" in content
            assert "Jetpack Compose" in content

    def test_kotlin_readme_documents_gradle_usage(self) -> None:
        """Kotlin README documents Gradle build and test commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "gradle assembleDebug" in content
            assert "gradle testDebugUnitTest" in content
            assert "settings.gradle.kts" in content

    def test_kotlin_readme_documents_missing_gradle_wrapper(self) -> None:
        """README tells users to create the wrapper (it is not generated)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "gradle wrapper" in content
            assert "not generated" in content.lower()

    def test_kotlin_readme_only_checkmarks_generated_features(self) -> None:
        """Kotlin README ✅-marks the full generated pipeline.

        After #357 the quality toolchain (ktlint, detekt, pre-commit
        hooks, quality scripts) IS generated, and after #358 the CI
        pipeline is too — every one of them must carry a checkmark.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)

            assert "- ✅" in content
            wired = ("ktlint", "detekt", "Pre-commit hooks", "CI/CD pipeline")
            for feature in wired:
                assert any(
                    "✅" in line and feature in line for line in content.splitlines()
                ), f"README must advertise wired feature: {feature}"

    def test_kotlin_readme_advertises_generated_ci_pipeline(self) -> None:
        """The CI pipeline (#358) is generated — no 'Planned' disclosure left.

        Inverted from the #356/#357 scaffolds, which truthfully deferred
        CI under a 'Planned / coming soon' section. #358 generates
        .github/workflows/ci.yml, so the README must document it as real
        (ubuntu runners, the same check-all.sh) and drop the planned section.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Planned / coming soon" not in content
            assert ".github/workflows/ci.yml" in content
            assert "GitHub Actions (.github/workflows/ci.yml) running" in content
            assert "ubuntu" in content

    def test_kotlin_readme_instructs_pre_commit_install(self) -> None:
        """README tells users to install the now-generated pre-commit hooks.

        Inverted from the #356 foundation scaffold: #357 wires a Kotlin
        .pre-commit-config.yaml, so the README must document installing it.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "pre-commit install" in content

    def test_kotlin_readme_documents_quality_tool_installs(self) -> None:
        """README documents installing the brew-distributed quality tools."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "brew install gradle osv-scanner" in content
            assert "Gradle downloads ktlint and detekt itself" in content

    def test_kotlin_readme_documents_check_all_gate(self) -> None:
        """README points at the generated quality-gate entry point."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "./scripts/check-all.sh" in content


class TestJavaReadme:
    """Test the Java legacy Android Wear README content (#366)."""

    @staticmethod
    def _readme_content(tmpdir: str) -> str:
        """Generate the java README and return its text.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            The rendered README.md content.
        """
        config = ReadmeConfig(
            project_name="test-project",
            language="java",
            package_name="test_project",
        )
        files = ReadmeGenerator(Path(tmpdir), config).generate()
        readme_path: Path = files["README.md"]
        return readme_path.read_text()

    def test_java_readme_targets_legacy_android_wear(self) -> None:
        """README documents the Wear OS (legacy Android Wear) target."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Wear OS" in content
            assert "legacy Android Wear" in content
            assert "androidx.wear" in content

    def test_java_readme_documents_two_builds_split(self) -> None:
        """README explains that the APK build needs Android tooling."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "## The two builds" in content
            assert "Android Studio" in content
            assert "android-maven-plugin is unmaintained" in content

    def test_java_readme_documents_maven_usage(self) -> None:
        """README documents the pure-logic Maven commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "mvn test" in content
            assert "mvn clean verify" in content
            assert "mvn spotless:check" in content
            assert "brew install osv-scanner" in content
            assert "mvn checkstyle:check" in content
            assert "mvn pmd:check" in content
            # The honest SpotBugs invocation compiles first:
            # spotbugs:check silently skips without compiled classes.
            assert "mvn compile spotbugs:check" in content

    def test_java_readme_advertises_the_wired_quality_tooling(self) -> None:
        """README advertises the #367 quality tooling as real.

        With the #367 toolchain (google-java-format, Maven-goal
        pre-commit hooks, quality scripts, PMD complexity gate, ArchUnit
        architecture test) and the #366 CI pipeline both generated,
        every roadmap item is real and the 'Planned / coming soon'
        section is gone — the Kotlin (#360) / C/C++ (#365) precedent.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Planned / coming soon" not in content
            assert ".github/workflows/ci.yml" in content
            assert "✅ Pre-commit hooks" in content
            assert "✅ Quality scripts" in content
            assert "./scripts/check-all.sh" in content
            assert "google-java-format" in content
            assert "ArchUnit" in content
            assert "plans/architecture" in content
            assert "pmd-ruleset.xml" in content

    def test_java_readme_documents_coverage_denominator_limit(self) -> None:
        """README discloses that app/ sits outside the coverage denominator."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "coverage denominator" in content

    def test_java_readme_names_the_sanitized_application_id(self) -> None:
        """README surfaces the com.example application ID."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "com.example.testproject" in content


class TestCsharpReadme:
    """Test the C# README content (#370)."""

    @staticmethod
    def _readme_content(tmpdir: str) -> str:
        """Generate the csharp README and return its text.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            The rendered README.md content.
        """
        config = ReadmeConfig(
            project_name="test-project",
            language="csharp",
            package_name="test_project",
        )
        files = ReadmeGenerator(Path(tmpdir), config).generate()
        readme_path: Path = files["README.md"]
        return readme_path.read_text()

    def test_csharp_readme_advertises_the_wired_quality_tooling(self) -> None:
        """README advertises the #370 quality tooling as real.

        With the #370 toolchain (dotnet format + Roslyn-analyzer
        pre-commit hooks, quality scripts, the CA1502 complexity gate,
        the NetArchTest architecture template) and the foundation CI
        pipeline both generated, every roadmap item is real — the
        Kotlin (#360) / C/C++ (#365) / Java (#367) precedent.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Planned / coming soon" not in content
            assert ".github/workflows/ci.yml" in content
            assert "./scripts/check-all.sh" in content
            assert "NetArchTest" in content
            assert "plans/architecture" in content
            assert "CodeMetricsConfig.txt" in content

    def test_csharp_readme_documents_dotnet_usage(self) -> None:
        """README documents the dotnet CLI quality commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "dotnet test" in content
            assert "dotnet build" in content
            assert "dotnet format --verify-no-changes" in content
            assert "dotnet test /p:CollectCoverage=true" in content

    def test_csharp_readme_documents_threshold_homes(self) -> None:
        """README points at the single homes of the numeric gates.

        The >=90% coverage bound lives in the csproj and the <=10
        complexity bound in CodeMetricsConfig.txt; the README must
        direct readers there rather than inventing a third home.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "test-project.csproj" in content
            assert "CA1502" in content

    def test_csharp_readme_structure_matches_generated_tree(self) -> None:
        """README's structure block names only files init generates.

        The truthfulness contract: no solution (.sln) file is generated
        and the test scaffold is tests/MainTests.cs, so the README must
        not claim otherwise.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert ".sln" not in content
            assert "UnitTests.cs" not in content
            assert "MainTests.cs" in content
            assert "src/Program.cs" in content or "Program.cs" in content


class TestRubyReadme:
    """Test the Ruby README content (#373)."""

    @staticmethod
    def _readme_content(tmpdir: str) -> str:
        """Generate the ruby README and return its text.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            The rendered README.md content.
        """
        config = ReadmeConfig(
            project_name="test-project",
            language="ruby",
            package_name="test_project",
        )
        files = ReadmeGenerator(Path(tmpdir), config).generate()
        readme_path: Path = files["README.md"]
        return readme_path.read_text()

    def test_ruby_readme_advertises_the_wired_quality_tooling(self) -> None:
        """README advertises the #373 quality tooling as real.

        With the #373 toolchain (the RuboCop pre-commit hook, quality
        scripts, the SimpleCov coverage gate, the Packwerk architecture
        configs) and the foundation CI pipeline both generated, every
        advertised item is real — the Kotlin (#360) / C/C++ (#365) /
        Java (#367) / C# (#370) precedent.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert ".github/workflows/ci.yml" in content
            assert "./scripts/check-all.sh" in content
            assert "Packwerk" in content
            assert "plans/architecture" in content
            assert ".rubocop.yml" in content

    def test_ruby_readme_documents_bundler_usage(self) -> None:
        """README documents the bundler-driven quality commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "bundle install" in content
            assert "bundle exec rspec" in content
            assert "bundle exec rubocop" in content
            assert "COVERAGE=true bundle exec rspec" in content

    def test_ruby_readme_documents_threshold_homes(self) -> None:
        """README points at the single homes of the numeric gates.

        The >=90% coverage bound lives in spec/spec_helper.rb and the
        <=10 complexity bound in .rubocop.yml; the README must direct
        readers there rather than inventing a third home.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "spec_helper.rb" in content
            assert "Metrics/CyclomaticComplexity" in content

    def test_ruby_readme_structure_matches_generated_tree(self) -> None:
        """README's structure block names only files init generates.

        The truthfulness contract: the scaffold is lib/{package}.rb and
        spec/{package}_spec.rb, no Gemfile.lock is generated, and Reek/
        Sorbet/RBS are not wired — the pre-#373 README claimed all of
        them.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "lib/main.rb" not in content
            assert "main_spec.rb" not in content
            assert "Gemfile.lock" not in content
            assert "Reek" not in content
            assert "Sorbet" not in content
            assert "lib/test_project.rb" in content
            assert "test_project_spec.rb" in content

    def test_ruby_readme_is_honest_about_brakeman(self) -> None:
        """Brakeman is documented as Rails-only, not advertised as wired.

        brakeman errors on non-Rails projects, so the README must
        position it as the add-on for when Rails is adopted while
        bundler-audit is the real generated security gate.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "bundler-audit" in content
            assert "Brakeman" in content
            assert "Rails" in content


class TestCppReadme:
    """Test C/C++ Tizen-specific README content (#361/#362)."""

    @staticmethod
    def _readme_content(tmpdir: str) -> str:
        """Generate the cpp README and return its text.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            The rendered README.md content.
        """
        config = ReadmeConfig(
            project_name="test-project",
            language="cpp",
            package_name="test_project",
        )
        files = ReadmeGenerator(Path(tmpdir), config).generate()
        readme_path: Path = files["README.md"]
        return readme_path.read_text()

    def test_cpp_readme_mentions_tizen_watch_target(self) -> None:
        """cpp README documents the Tizen native Galaxy Watch target."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Tizen" in content
            assert "Galaxy Watch" in content
            assert "org.example.testproject" in content

    def test_cpp_readme_advertises_generated_ci_pipeline(self) -> None:
        """The CI pipeline (#363) is generated — no 'Planned' disclosure left.

        Inverted from the #361/#362 scaffolds, which truthfully deferred
        CI under a 'Planned / coming soon' section. #363 generates
        .github/workflows/ci.yml, so the README must document it as real
        (ubuntu runners, the same check-all.sh) and drop the planned
        section (#365).
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Planned / coming soon" not in content
            assert ".github/workflows/ci.yml" in content
            assert "GitHub Actions (`.github/workflows/ci.yml`) running" in content
            assert "ubuntu" in content

    def test_cpp_readme_only_checkmarks_generated_features(self) -> None:
        """cpp README ✅-marks the full generated pipeline.

        After #362 the quality toolchain (clang-format/clang-tidy/cppcheck,
        pre-commit hooks, quality scripts, architecture rules) IS generated,
        and after #363 the CI pipeline is too — every one of them must
        carry a checkmark.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)

            wired = (
                "clang-format",
                "clang-tidy",
                "Pre-commit hooks",
                "lizard",
                "CI/CD pipeline",
            )
            for feature in wired:
                assert any(
                    "✅" in line and feature in line for line in content.splitlines()
                ), f"README must advertise wired feature: {feature}"

    def test_cpp_readme_instructs_pre_commit_install(self) -> None:
        """README tells users to install the now-generated pre-commit hooks.

        Inverted from the #361 foundation scaffold: #362 wires a cpp
        .pre-commit-config.yaml, so the README must document installing it.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "pre-commit install" in content

    def test_cpp_readme_documents_quality_tool_installs(self) -> None:
        """README documents installing the quality toolchain.

        LLVM and cppcheck come from brew or apt; the pinned Python tools
        come from pipx, at the versions CI installs.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "brew install cmake llvm cppcheck osv-scanner pipx" in content
            assert "apt-get install cmake clang-tidy cppcheck pipx" in content
            ci = CIGenerator(language="cpp").generate_workflow_from_template().content
            for tool in ("clang-format", "conan", "flawfinder", "gcovr", "lizard"):
                (version,) = re.findall(rf"pipx install {tool}==([\d.]+)", content)
                name = f"{tool.upper().replace('-', '_')}_VERSION"
                assert f'{name}: "{version}"' in ci

    def test_cpp_readme_documents_check_all_gate(self) -> None:
        """README points at the generated quality-gate entry point."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "./scripts/check-all.sh" in content

    def test_cpp_readme_documents_coverage_denominator_limit(self) -> None:
        """README discloses that main.cpp is outside the coverage gate.

        src/main.cpp needs the Tizen SDK and is not part of the host
        build, so the >=90% lcov gate cannot see it; the README must say
        so instead of implying whole-project coverage.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "coverage denominator" in content

    def test_cpp_readme_documents_tizen_studio_split(self) -> None:
        """README explains the plain-CMake vs Tizen Studio build split."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "Tizen Studio" in content
            assert "tizen package" in content
            assert "no Tizen Studio" in content

    def test_cpp_readme_documents_cmake_conan_commands(self) -> None:
        """README documents the Conan install and CMake/CTest commands."""
        with tempfile.TemporaryDirectory() as tmpdir:
            content = self._readme_content(tmpdir)
            assert "conan install . --output-folder=build --build=missing" in content
            assert "cmake --build build" in content
            assert "ctest --test-dir build" in content


class TestTypeScriptReadmeCommands:
    """The README only tells people to run commands the project has."""

    def _generate(self, tmp_path: Path) -> tuple[str, dict[str, str]]:
        """Return the README and the npm scripts of a new TypeScript app."""
        config = ReadmeConfig("my-app", "typescript", "my_app")
        ReadmeGenerator(tmp_path, config).generate()
        manifest = ASSET_ROOT / "reference/manifests/typescript/package.json"
        scripts = json.loads(manifest.read_text(encoding="utf-8"))["scripts"]
        return (tmp_path / "README.md").read_text(encoding="utf-8"), scripts

    def test_every_npm_command_exists(self, tmp_path: Path) -> None:
        """A name after `npm run`, `npm start` or `npm test` is a script."""
        readme, scripts = self._generate(tmp_path)

        named = re.findall(r"^npm (?:run )?([\w:-]+)$", readme, re.MULTILINE)

        assert {"build", "start", "test"} <= set(named)
        assert set(named) - {"ci"} <= set(scripts)

    def test_names_the_one_command_ci_runs(self, tmp_path: Path) -> None:
        """Newcomers see the full check before the single tools."""
        readme, _ = self._generate(tmp_path)

        assert readme.index("./scripts/check-all.sh") < readme.index("npm test")
