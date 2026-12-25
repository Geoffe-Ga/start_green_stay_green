"""Unit tests for metrics generator.

Tests MetricsGenerator class for quality metrics configuration generation
across multiple languages and configurations.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from unittest.mock import patch

import pytest
import yaml

from start_green_stay_green.generators.metrics import LANGUAGE_TOOLS
from start_green_stay_green.generators.metrics import MetricConfig
from start_green_stay_green.generators.metrics import MetricsGenerationConfig
from start_green_stay_green.generators.metrics import MetricsGenerator
from start_green_stay_green.generators.metrics import STANDARD_METRICS
from start_green_stay_green.generators.metrics import ci_status
from start_green_stay_green.generators.metrics import count_ci_jobs
from start_green_stay_green.generators.metrics import count_precommit_hooks
from start_green_stay_green.generators.metrics import precommit_status


class TestMetricConfig:
    """Test MetricConfig dataclass."""

    def test_metric_config_creation(self) -> None:
        """Test creating MetricConfig with all fields."""
        config = MetricConfig(
            name="Code Coverage",
            threshold="≥90%",
            tool="pytest-cov",
            enabled=True,
            badge_available=True,
            ci_enforced=True,
        )

        assert config.name == "Code Coverage"
        assert config.threshold == "≥90%"
        assert config.tool == "pytest-cov"
        assert config.enabled
        assert config.badge_available
        assert config.ci_enforced

    def test_metric_config_defaults(self) -> None:
        """Test MetricConfig default values."""
        config = MetricConfig(
            name="Test Metric",
            threshold="≥80%",
            tool="test-tool",
        )

        assert config.enabled
        assert config.badge_available
        assert config.ci_enforced

    def test_metric_config_immutable(self) -> None:
        """Test that MetricConfig is immutable (frozen)."""
        config = MetricConfig(
            name="Test",
            threshold="≥90%",
            tool="tool",
        )

        with pytest.raises(AttributeError):
            config.name = "Changed"  # type: ignore[misc]


class TestMetricsGenerationConfig:
    """Test MetricsGenerationConfig dataclass."""

    def test_config_creation_minimal(self) -> None:
        """Test creating config with minimal required fields."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test-project",
        )

        assert config.language == "python"
        assert config.project_name == "test-project"
        assert config.coverage_threshold == 90
        assert config.mutation_threshold == 80
        assert config.complexity_threshold == 10

    def test_config_creation_custom(self) -> None:
        """Test creating config with custom thresholds."""
        config = MetricsGenerationConfig(
            language="typescript",
            project_name="my-app",
            coverage_threshold=85,
            branch_coverage_threshold=80,
            mutation_threshold=75,
            complexity_threshold=15,
            enable_sonarqube=True,
            enable_badges=False,
            enable_dashboard=False,
        )

        assert config.coverage_threshold == 85
        assert config.branch_coverage_threshold == 80
        assert config.mutation_threshold == 75
        assert config.complexity_threshold == 15
        assert config.enable_sonarqube
        assert not config.enable_badges
        assert not config.enable_dashboard

    def test_config_all_defaults(self) -> None:
        """Test all default values are set correctly."""
        config = MetricsGenerationConfig(
            language="go",
            project_name="go-service",
        )

        assert config.coverage_threshold == 90
        assert config.branch_coverage_threshold == 85
        assert config.mutation_threshold == 80
        assert config.complexity_threshold == 10
        assert config.cognitive_complexity_threshold == 15
        assert config.maintainability_threshold == 20
        assert config.debt_ratio_threshold == 5
        assert config.doc_coverage_threshold == 95
        assert config.dependency_freshness_days == 30
        assert not config.enable_sonarqube
        assert config.enable_badges
        assert config.enable_dashboard


class TestStandardMetrics:
    """Test STANDARD_METRICS constant."""

    def test_has_all_ten_metrics(self) -> None:
        """Test that STANDARD_METRICS contains all 10 metrics."""
        expected_metrics = {
            "code_coverage",
            "branch_coverage",
            "mutation_score",
            "cyclomatic_complexity",
            "cognitive_complexity",
            "maintainability_index",
            "technical_debt_ratio",
            "documentation_coverage",
            "dependency_freshness",
            "security_vulnerabilities",
        }

        assert set(STANDARD_METRICS.keys()) == expected_metrics

    def test_metric_configs_valid(self) -> None:
        """Test that all metric configs are valid MetricConfig instances."""
        for metric_config in STANDARD_METRICS.values():
            assert isinstance(metric_config, MetricConfig)
            assert metric_config.name
            assert metric_config.threshold
            assert metric_config.tool

    def test_code_coverage_metric(self) -> None:
        """Test code coverage metric configuration."""
        metric = STANDARD_METRICS["code_coverage"]
        assert metric.name == "Code Coverage"
        assert metric.threshold == "≥90%"
        assert metric.badge_available
        assert metric.ci_enforced

    def test_mutation_score_metric(self) -> None:
        """Test mutation score metric (periodic, not continuous)."""
        metric = STANDARD_METRICS["mutation_score"]
        assert metric.name == "Mutation Score"
        assert metric.threshold == "≥80%"
        assert not metric.ci_enforced  # Periodic quality gate


class TestLanguageTools:
    """Test LANGUAGE_TOOLS constant."""

    def test_supports_required_languages(self) -> None:
        """Test that all required languages are supported."""
        required_languages = {
            "python",
            "typescript",
            "javascript",
            "go",
            "rust",
            "swift",
            "kotlin",
            "cpp",
            "java",
            "csharp",
            "ruby",
        }
        assert required_languages.issubset(set(LANGUAGE_TOOLS.keys()))

    def test_csharp_tools(self) -> None:
        """Test C# tool mappings (#370).

        Each tool appears in exactly one category: Coverlet owns
        coverage (the >=90% bound lives in the csproj), the Roslyn
        CA1502 rule owns complexity (threshold in CodeMetricsConfig.txt),
        SecurityCodeScan owns source-level security, the vulnerable-
        package listing owns dependency CVEs, and Stryker.NET is a
        periodic mutation gate like pitest/mull/muter.
        """
        tools = LANGUAGE_TOOLS["csharp"]
        assert tools["coverage"] == "Coverlet (dotnet test /p:CollectCoverage=true)"
        assert tools["mutation"] == "Stryker.NET (dotnet stryker)"
        assert tools["complexity"] == "Roslyn CA1502 (CodeMetricsConfig.txt)"
        assert tools["documentation"] == "DocFX"
        assert tools["security"] == "SecurityCodeScan (Roslyn analyzer)"
        assert tools["dependency_check"] == (
            "dotnet list package --vulnerable --include-transitive"
        )

    def test_csharp_tools_do_not_double_list_across_categories(self) -> None:
        """No C# tool is claimed by two metric categories."""
        tools = LANGUAGE_TOOLS["csharp"]
        names_per_category = {
            "coverage": {"Coverlet"},
            "complexity": {"CA1502"},
            "security": {"SecurityCodeScan"},
            "documentation": {"DocFX"},
        }
        for category, names in names_per_category.items():
            for other_category, other_names in names_per_category.items():
                if category != other_category:
                    assert names.isdisjoint(other_names)
            for name in names:
                assert name in tools[category]

    def test_ruby_tools(self) -> None:
        """Test Ruby tool mappings (#373).

        Each tool appears in exactly one category: SimpleCov owns
        coverage (the >=90% bound lives in spec/spec_helper.rb),
        RuboCop's Metrics/CyclomaticComplexity cop owns complexity
        (threshold in .rubocop.yml), bundler-audit owns security
        (dependency CVEs; Brakeman applies only once Rails is adopted),
        `bundle outdated` owns dependency staleness, and mutant is a
        periodic mutation gate like pitest/mull/muter/Stryker.
        """
        tools = LANGUAGE_TOOLS["ruby"]
        assert tools["coverage"] == "SimpleCov (COVERAGE=true bundle exec rspec)"
        assert tools["mutation"] == "mutant (bundle exec mutant run)"
        assert tools["complexity"] == (
            "RuboCop Metrics/CyclomaticComplexity (.rubocop.yml)"
        )
        assert tools["documentation"] == "YARD"
        assert tools["security"] == "bundler-audit (bundle exec bundler-audit check)"
        assert tools["dependency_check"] == "bundle outdated"

    def test_ruby_tools_do_not_double_list_across_categories(self) -> None:
        """No Ruby tool is claimed by two metric categories.

        bundler-audit in particular owns exactly one category
        (security); dependency staleness goes to `bundle outdated`.
        """
        tools = LANGUAGE_TOOLS["ruby"]
        names_per_category = {
            "coverage": {"SimpleCov"},
            "complexity": {"Metrics/CyclomaticComplexity"},
            "security": {"bundler-audit"},
            "documentation": {"YARD"},
            "dependency_check": {"bundle outdated"},
        }
        for category, names in names_per_category.items():
            for other_category, other_names in names_per_category.items():
                if category != other_category:
                    assert names.isdisjoint(other_names)
            for name in names:
                assert name in tools[category]

    def test_java_tools(self) -> None:
        """Test Java tool mappings (#367).

        Each tool appears in exactly one category: the pom's JaCoCo
        plugin owns coverage (the >=90% bound lives in pom.xml), PMD's
        CyclomaticComplexity rule owns complexity, SpotBugs owns
        security, and pitest is a periodic mutation gate like mull/muter.
        """
        tools = LANGUAGE_TOOLS["java"]
        assert tools["coverage"] == "JaCoCo (mvn jacoco:check)"
        assert tools["mutation"] == "pitest"
        assert tools["complexity"] == "PMD (CyclomaticComplexity, pmd-ruleset.xml)"
        assert tools["documentation"] == "javadoc"
        assert tools["security"] == "SpotBugs (mvn spotbugs:check)"
        assert tools["dependency_check"] == (
            "osv-scanner (CycloneDX SBOM)"
        )

    def test_java_tools_do_not_double_list_across_categories(self) -> None:
        """No Java tool is claimed by two metric categories.

        The review lesson from the CI generator: listing one tool under
        two categories overstates the toolchain. Coverage/complexity/
        security/docs must each name disjoint tools.
        """
        tools = LANGUAGE_TOOLS["java"]
        names_per_category = {
            "coverage": {"JaCoCo"},
            "complexity": {"PMD"},
            "security": {"SpotBugs"},
            "documentation": {"javadoc"},
        }
        for category, names in names_per_category.items():
            for other_category, other_names in names_per_category.items():
                if category != other_category:
                    assert names.isdisjoint(other_names)
            for name in names:
                assert name in tools[category]

    def test_cpp_tools(self) -> None:
        """Test C/C++ tool mappings (#362).

        Each tool appears in exactly one category: lizard owns
        complexity, cppcheck + flawfinder own security, and mutation
        (mull) is a periodic gate like pitest/muter.
        """
        tools = LANGUAGE_TOOLS["cpp"]
        assert tools["coverage"] == "gcovr (cmake -DENABLE_COVERAGE=ON + ctest)"
        assert tools["mutation"] == "mull"
        assert tools["complexity"] == "lizard (CCN)"
        assert tools["documentation"] == "doxygen"
        assert tools["security"] == "cppcheck + flawfinder"
        assert tools["dependency_check"] == "osv-scanner (Conan lockfile)"

    def test_cpp_tools_do_not_double_list_across_categories(self) -> None:
        """No C/C++ tool is claimed by two metric categories.

        The review lesson from the CI generator: listing one tool under
        two categories overstates the toolchain. Coverage/complexity/
        security/docs must each name disjoint tools.
        """
        tools = LANGUAGE_TOOLS["cpp"]
        names_per_category = {
            "coverage": {"gcovr"},
            "complexity": {"lizard"},
            "security": {"cppcheck", "flawfinder"},
            "documentation": {"doxygen"},
        }
        for category, names in names_per_category.items():
            for other_category, other_names in names_per_category.items():
                if category != other_category:
                    assert names.isdisjoint(other_names)
            for name in names:
                assert name in tools[category]

    def test_kotlin_tools(self) -> None:
        """Test Kotlin tool mappings (#357)."""
        tools = LANGUAGE_TOOLS["kotlin"]
        assert tools["coverage"] == "kover (./gradlew koverVerifyDebug)"
        assert tools["mutation"] == "pitest"
        assert tools["complexity"] == "detekt (CyclomaticComplexMethod)"
        assert tools["documentation"] == "dokka"
        assert tools["security"] == "detekt (potential-bugs) + gitleaks"
        assert tools["dependency_check"] == "osv-scanner (Gradle lockfile)"

    def test_swift_tools(self) -> None:
        """Test Swift tool mappings (#352)."""
        tools = LANGUAGE_TOOLS["swift"]
        assert tools["coverage"] == "swift test --enable-code-coverage + llvm-cov"
        assert tools["mutation"] == "muter"
        assert tools["complexity"] == "swiftlint (cyclomatic_complexity)"
        assert tools["documentation"] == "swift-docc"
        assert tools["security"] == "swiftlint + periphery"

    def test_python_tools(self) -> None:
        """Test Python tool mappings."""
        tools = LANGUAGE_TOOLS["python"]
        assert tools["coverage"] == "pytest-cov"
        assert tools["mutation"] == "mutmut"
        assert tools["complexity"] == "radon"
        assert tools["documentation"] == "pydocstyle"
        assert tools["security"] == "pip-audit"

    def test_typescript_tools(self) -> None:
        """Test TypeScript tool mappings."""
        tools = LANGUAGE_TOOLS["typescript"]
        assert tools["coverage"] == "jest"
        assert tools["mutation"] == "stryker"
        assert tools["complexity"] == "eslint"

    def test_all_languages_have_required_tools(self) -> None:
        """Test that all languages have required tool categories."""
        required_tools = {
            "coverage",
            "mutation",
            "complexity",
            "documentation",
            "security",
        }

        for language, tools in LANGUAGE_TOOLS.items():
            assert required_tools.issubset(
                set(tools.keys())
            ), f"{language} missing tools: {required_tools - set(tools.keys())}"


class TestMetricsGeneratorInit:
    """Test MetricsGenerator initialization."""

    def test_init_with_orchestrator(self) -> None:
        """Test initializing generator with orchestrator."""
        orchestrator = Mock()
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )

        with pytest.warns(DeprecationWarning, match="'orchestrator' parameter"):
            generator = MetricsGenerator(orchestrator, config)

        assert generator.orchestrator is orchestrator
        assert generator.config is config

    def test_init_without_orchestrator(self) -> None:
        """Test initializing generator without orchestrator."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )

        generator = MetricsGenerator(None, config)

        assert generator.orchestrator is None
        assert generator.config is config

    def test_init_validates_empty_language(self) -> None:
        """Test that empty language raises ValueError."""
        config = MetricsGenerationConfig(
            language="",
            project_name="test",
        )

        with pytest.raises(ValueError, match="Language cannot be empty"):
            MetricsGenerator(None, config)

    def test_init_validates_empty_project_name(self) -> None:
        """Test that empty project name raises ValueError."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="",
        )

        with pytest.raises(ValueError, match="Project name cannot be empty"):
            MetricsGenerator(None, config)

    def test_init_validates_unsupported_language(self) -> None:
        """Test that unsupported language raises ValueError."""
        config = MetricsGenerationConfig(
            language="cobol",
            project_name="legacy-app",
        )

        with pytest.raises(ValueError, match="Unsupported language: cobol"):
            MetricsGenerator(None, config)

    def test_init_validates_coverage_threshold_bounds(self) -> None:
        """Test that coverage threshold must be 0-100."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=101,
        )

        with pytest.raises(
            ValueError, match="Coverage threshold must be between 0 and 100"
        ):
            MetricsGenerator(None, config)

        config_negative = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=-1,
        )

        with pytest.raises(
            ValueError, match="Coverage threshold must be between 0 and 100"
        ):
            MetricsGenerator(None, config_negative)

    def test_init_validates_branch_coverage_threshold(self) -> None:
        """Test branch coverage threshold validation."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            branch_coverage_threshold=150,
        )

        with pytest.raises(
            ValueError,
            match="Branch coverage threshold must be between 0 and 100",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_mutation_threshold(self) -> None:
        """Test mutation threshold validation."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            mutation_threshold=200,
        )

        with pytest.raises(
            ValueError, match="Mutation threshold must be between 0 and 100"
        ):
            MetricsGenerator(None, config)

    def test_init_validates_debt_ratio_threshold(self) -> None:
        """Test debt ratio threshold validation (Issue #4)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            debt_ratio_threshold=150,
        )

        with pytest.raises(
            ValueError,
            match="Technical debt ratio threshold must be between 0 and 100",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_doc_coverage_threshold(self) -> None:
        """Test documentation coverage threshold validation (Issue #4)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            doc_coverage_threshold=105,
        )

        with pytest.raises(
            ValueError,
            match="Documentation coverage threshold must be between 0 and 100",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_complexity_threshold_non_negative(self) -> None:
        """Test complexity threshold cannot be negative (Issue #5)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            complexity_threshold=-5,
        )

        with pytest.raises(
            ValueError,
            match="Cyclomatic complexity threshold must be non-negative",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_cognitive_complexity_non_negative(self) -> None:
        """Test cognitive complexity threshold cannot be negative (Issue #5)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            cognitive_complexity_threshold=-10,
        )

        with pytest.raises(
            ValueError,
            match="Cognitive complexity threshold must be non-negative",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_maintainability_threshold_non_negative(self) -> None:
        """Test maintainability threshold cannot be negative (Issue #5)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            maintainability_threshold=-1,
        )

        with pytest.raises(
            ValueError,
            match="Maintainability index threshold must be non-negative",
        ):
            MetricsGenerator(None, config)

    def test_init_validates_dependency_freshness_non_negative(self) -> None:
        """Test dependency freshness days cannot be negative (Issue #5)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            dependency_freshness_days=-30,
        )

        with pytest.raises(
            ValueError, match="Dependency freshness days must be non-negative"
        ):
            MetricsGenerator(None, config)

    def test_init_validates_project_name_alphanumeric(self) -> None:
        """Test project name validation (Issue #1 - injection prevention)."""
        # Invalid characters
        invalid_names = [
            "test project",  # Space
            "test<script>",  # HTML tag
            "test;rm -rf /",  # Shell injection
            "test&&malicious",  # Command injection
            "test|pipe",  # Pipe character
            "test$var",  # Variable expansion
            "test`cmd`",  # Command substitution
            "../../../etc/passwd",  # Path traversal
        ]

        for invalid_name in invalid_names:
            config = MetricsGenerationConfig(
                language="python",
                project_name=invalid_name,
            )

            with pytest.raises(
                ValueError,
                match=r"Invalid project name.*alphanumeric characters",
            ):
                MetricsGenerator(None, config)

    def test_init_accepts_valid_project_names(self) -> None:
        """Test that valid project names are accepted."""
        valid_names = [
            "test-project",
            "test_project",
            "TestProject123",
            "my-awesome-app_v2",
            "PROJECT_NAME",
        ]

        for valid_name in valid_names:
            config = MetricsGenerationConfig(
                language="python",
                project_name=valid_name,
            )
            # Should not raise
            generator = MetricsGenerator(None, config)
            assert generator.config.project_name == valid_name


class TestSecurityValidations:
    """Test security-related validations (Issues #1, #2)."""

    def test_output_dir_validation_blocks_etc(self) -> None:
        """Test that /etc directory is blocked (Issue #2)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        with pytest.raises(
            ValueError,
            match="dangerous system path",
        ):
            generator.write_metrics_config(Path("/etc"))

    def test_output_dir_validation_blocks_sys(self) -> None:
        """Test that /sys directory is blocked (Issue #2)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        with pytest.raises(
            ValueError,
            match="dangerous system path",
        ):
            generator.write_dashboard(Path("/sys"))

    def test_output_dir_validation_blocks_ssh(self) -> None:
        """Test that ~/.ssh directory is blocked (Issue #2)."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        ssh_path = Path.home() / ".ssh"
        with pytest.raises(
            ValueError,
            match="dangerous system path",
        ):
            generator.write_badges(ssh_path)

    def test_output_dir_validation_allows_safe_paths(self) -> None:
        """Test that safe paths are allowed."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            safe_path = Path(tmpdir) / "project" / "metrics"
            # Should not raise
            result = generator.write_metrics_config(safe_path)
            assert result.exists()

    @patch(
        "start_green_stay_green.generators.metrics.DANGEROUS_PATHS",
        {"/run", "/etc"},
    )
    def test_output_dir_no_false_positive_on_substring_match(self) -> None:
        """Test that paths containing dangerous substrings are not blocked (#209).

        On Ubuntu, /var/run resolves to /run via symlink. A naive substring
        check would block /home/runner/work/... because '/run' appears in
        '/runner'. The fix uses proper path ancestry checks.
        """
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            # Create path that contains '/run' as a substring (like /runner)
            runner_path = Path(tmpdir) / "runner" / "work" / "docs"
            runner_path.mkdir(parents=True)
            # Should NOT raise — /runner is not a child of /run
            result = generator.write_dashboard(runner_path)
            assert result is not None
            assert result.exists()

    def test_dashboard_html_escapes_project_name(self) -> None:
        """Test that project name is HTML-escaped in dashboard (Issue #1)."""
        # Test with a valid project name (only alphanumeric, hyphens, underscores)
        config = MetricsGenerationConfig(
            language="python",
            project_name="test-project",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()
        assert dashboard is not None
        assert "test-project" in dashboard

        # HTML escaping is applied even though validation already blocks invalid names
        # This is defense-in-depth


class TestMetricsGeneratorToolSelection:
    """Test tool selection for different languages."""

    def test_get_python_tools(self) -> None:
        """Test getting tools for Python projects."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="py-app",
        )
        generator = MetricsGenerator(None, config)

        assert generator._get_tool_for_language("coverage") == "pytest-cov"
        assert generator._get_tool_for_language("mutation") == "mutmut"
        assert generator._get_tool_for_language("complexity") == "radon"
        assert generator._get_tool_for_language("security") == "pip-audit"

    def test_get_typescript_tools(self) -> None:
        """Test getting tools for TypeScript projects."""
        config = MetricsGenerationConfig(
            language="typescript",
            project_name="ts-app",
        )
        generator = MetricsGenerator(None, config)

        assert generator._get_tool_for_language("coverage") == "jest"
        assert generator._get_tool_for_language("mutation") == "stryker"
        assert generator._get_tool_for_language("complexity") == "eslint"

    def test_get_go_tools(self) -> None:
        """Test getting tools for Go projects."""
        config = MetricsGenerationConfig(
            language="go",
            project_name="go-service",
        )
        generator = MetricsGenerator(None, config)

        assert generator._get_tool_for_language("coverage") == "go test -cover"
        assert generator._get_tool_for_language("mutation") == "go-mutesting"

    def test_get_unknown_tool_returns_unknown(self) -> None:
        """Test that unknown metric type returns 'unknown'."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        assert generator._get_tool_for_language("nonexistent") == "unknown"


class TestMetricsConfigGeneration:
    """Test metrics configuration generation."""

    def test_generate_metrics_config_structure(self) -> None:
        """Test that generated config has correct structure."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test-project",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()

        assert "project" in metrics_config
        assert "language" in metrics_config
        assert "metrics" in metrics_config
        assert metrics_config["project"] == "test-project"
        assert metrics_config["language"] == "python"

    def test_generate_metrics_config_all_metrics(self) -> None:
        """Test that all 10 metrics are in generated config."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        expected_metrics = {
            "code_coverage",
            "branch_coverage",
            "mutation_score",
            "cyclomatic_complexity",
            "cognitive_complexity",
            "maintainability_index",
            "technical_debt_ratio",
            "documentation_coverage",
            "dependency_freshness",
            "security_vulnerabilities",
        }

        assert set(metrics.keys()) == expected_metrics

    def test_generate_metrics_config_thresholds(self) -> None:
        """Test that custom thresholds are applied."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=85,
            branch_coverage_threshold=80,
            mutation_threshold=75,
            complexity_threshold=15,
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics["code_coverage"]["threshold"] == 85
        assert metrics["branch_coverage"]["threshold"] == 80
        assert metrics["mutation_score"]["threshold"] == 75
        assert metrics["cyclomatic_complexity"]["threshold"] == 15

    def test_generate_metrics_config_ci_enforcement(self) -> None:
        """Test CI enforcement flags are set correctly."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        # Should be enforced in CI
        assert metrics["code_coverage"]["enforce_in_ci"]
        assert metrics["branch_coverage"]["enforce_in_ci"]
        assert metrics["cyclomatic_complexity"]["enforce_in_ci"]
        assert metrics["documentation_coverage"]["enforce_in_ci"]

        # Should NOT be enforced in CI (periodic only)
        assert not metrics["mutation_score"]["enforce_in_ci"]
        assert not metrics["cognitive_complexity"]["enforce_in_ci"]

    def test_generate_metrics_config_language_specific_tools(self) -> None:
        """Test that language-specific tools are selected."""
        config = MetricsGenerationConfig(
            language="typescript",
            project_name="ts-app",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics["code_coverage"]["tool"] == "jest"
        assert metrics["mutation_score"]["tool"] == "stryker"

    def test_generate_metrics_config_swift_tools(self) -> None:
        """Swift metric config reports llvm-cov coverage and SwiftLint (#352)."""
        config = MetricsGenerationConfig(
            language="swift",
            project_name="watch-app",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics_config["language"] == "swift"
        assert (
            metrics["code_coverage"]["tool"]
            == "swift test --enable-code-coverage + llvm-cov"
        )
        assert (
            metrics["cyclomatic_complexity"]["tool"]
            == "swiftlint (cyclomatic_complexity)"
        )
        assert metrics["code_coverage"]["threshold"] == 90
        assert metrics["cyclomatic_complexity"]["threshold"] == 10

    def test_generate_metrics_config_kotlin_tools(self) -> None:
        """Kotlin metric config reports Kover coverage and detekt (#357)."""
        config = MetricsGenerationConfig(
            language="kotlin",
            project_name="wear-app",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics_config["language"] == "kotlin"
        assert metrics["code_coverage"]["tool"] == "kover (./gradlew koverVerifyDebug)"
        assert (
            metrics["cyclomatic_complexity"]["tool"]
            == "detekt (CyclomaticComplexMethod)"
        )
        assert metrics["code_coverage"]["threshold"] == 90
        assert metrics["cyclomatic_complexity"]["threshold"] == 10

    def test_generate_metrics_config_cpp_tools(self) -> None:
        """C/C++ metric config reports gcovr coverage and lizard (#362)."""
        config = MetricsGenerationConfig(
            language="cpp",
            project_name="watch-app",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics_config["language"] == "cpp"
        assert (
            metrics["code_coverage"]["tool"]
            == "gcovr (cmake -DENABLE_COVERAGE=ON + ctest)"
        )
        assert metrics["cyclomatic_complexity"]["tool"] == "lizard (CCN)"
        assert metrics["code_coverage"]["threshold"] == 90
        assert metrics["cyclomatic_complexity"]["threshold"] == 10

    def test_generate_metrics_config_java_tools(self) -> None:
        """Java metric config reports JaCoCo coverage and PMD CCN (#367)."""
        config = MetricsGenerationConfig(
            language="java",
            project_name="wrist-timer",
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()
        metrics = metrics_config["metrics"]

        assert metrics_config["language"] == "java"
        assert metrics["code_coverage"]["tool"] == "JaCoCo (mvn jacoco:check)"
        assert (
            metrics["cyclomatic_complexity"]["tool"]
            == "PMD (CyclomaticComplexity, pmd-ruleset.xml)"
        )
        assert metrics["code_coverage"]["threshold"] == 90
        assert metrics["cyclomatic_complexity"]["threshold"] == 10


class TestSonarQubeGeneration:
    """Test SonarQube configuration generation."""

    def test_sonarqube_disabled_returns_none(self) -> None:
        """Test that SonarQube config is None when disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=False,
        )
        generator = MetricsGenerator(None, config)

        sonar_config = generator._generate_sonarqube_config()

        assert sonar_config is None

    def test_sonarqube_enabled_returns_config(self) -> None:
        """Test that SonarQube config is generated when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="my-project",
            enable_sonarqube=True,
        )
        generator = MetricsGenerator(None, config)

        sonar_config = generator._generate_sonarqube_config()

        assert sonar_config is not None
        assert "sonar.projectKey=my-project" in sonar_config
        assert "sonar.projectName=my-project" in sonar_config

    def test_sonarqube_includes_thresholds(self) -> None:
        """Test that SonarQube config includes all thresholds."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=True,
            coverage_threshold=85,
            complexity_threshold=12,
            cognitive_complexity_threshold=18,
            debt_ratio_threshold=3,
        )
        generator = MetricsGenerator(None, config)

        sonar_config = generator._generate_sonarqube_config()

        assert sonar_config is not None
        assert "sonar.coverage.threshold=85" in sonar_config
        assert "sonar.complexity.threshold=12" in sonar_config
        assert "sonar.cognitive.complexity.threshold=18" in sonar_config
        assert "sonar.debt.ratio.threshold=3" in sonar_config

    def test_sonarqube_python_specific_config(self) -> None:
        """Test Python-specific SonarQube configuration."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="py-app",
            enable_sonarqube=True,
        )
        generator = MetricsGenerator(None, config)

        sonar_config = generator._generate_sonarqube_config()

        assert sonar_config is not None
        assert "sonar.language=py" in sonar_config
        assert "sonar.python.coverage.reportPaths=coverage.xml" in sonar_config
        assert "sonar.python.version=3.11,3.12" in sonar_config

    def test_sonarqube_typescript_specific_config(self) -> None:
        """Test TypeScript-specific SonarQube configuration."""
        config = MetricsGenerationConfig(
            language="typescript",
            project_name="ts-app",
            enable_sonarqube=True,
        )
        generator = MetricsGenerator(None, config)

        sonar_config = generator._generate_sonarqube_config()

        assert sonar_config is not None
        assert "sonar.language=js" in sonar_config
        assert "sonar.javascript.lcov.reportPaths=coverage/lcov.info" in sonar_config


class TestBadgeGeneration:
    """Test GitHub badge generation."""

    def test_badges_disabled_returns_empty_list(self) -> None:
        """Test that badges are empty when disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_badges=False,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        assert not badges

    def test_badges_enabled_returns_list(self) -> None:
        """Test that badges are generated when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="my-project",
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        assert badges
        assert all(badge.startswith("![") for badge in badges)

    def test_badges_include_coverage(self) -> None:
        """Test that coverage badge is included."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test-project",
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        coverage_badges = [b for b in badges if "Coverage" in b]
        assert coverage_badges

    def test_badges_include_security(self) -> None:
        """Test that security badge is included."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        security_badges = [b for b in badges if "Security" in b or "security" in b]
        assert security_badges

    def test_badges_python_includes_docs(self) -> None:
        """Test that Python projects include docs badge."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="py-app",
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        docs_badges = [b for b in badges if "Docs" in b or "docs" in b]
        assert docs_badges

    def test_badges_sonarqube_when_enabled(self) -> None:
        """Test that SonarQube badge is included when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_badges=True,
            enable_sonarqube=True,
        )
        generator = MetricsGenerator(None, config)

        badges = generator._generate_badges()

        sonar_badges = [b for b in badges if "SonarQube" in b or "sonarcloud" in b]
        assert sonar_badges


class TestDashboardGeneration:
    """Test dashboard HTML template generation."""

    def test_dashboard_disabled_returns_none(self) -> None:
        """Test that dashboard is None when disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=False,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is None

    def test_dashboard_enabled_returns_html(self) -> None:
        """Test that dashboard HTML is generated when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="my-project",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "<!DOCTYPE html>" in dashboard
        assert "<html" in dashboard
        assert "</html>" in dashboard

    def test_dashboard_includes_project_name(self) -> None:
        """Test that dashboard includes project name."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="awesome-project",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "awesome-project" in dashboard

    def test_dashboard_includes_thresholds(self) -> None:
        """Test that dashboard displays configured thresholds."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            coverage_threshold=85,
            branch_coverage_threshold=80,
            mutation_threshold=75,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "≥85%" in dashboard  # coverage
        assert "≥80%" in dashboard  # branch coverage
        assert "≥75%" in dashboard  # mutation (re-added in #217)

    def test_dashboard_has_metric_cards(self) -> None:
        """Test that dashboard has metric card structure."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "metric-card" in dashboard
        assert "metric-name" in dashboard
        assert "metric-value" in dashboard
        assert "metric-threshold" in dashboard

    def test_dashboard_includes_css_styling(self) -> None:
        """Test that dashboard includes CSS styling."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "<style>" in dashboard
        assert "</style>" in dashboard
        assert "grid" in dashboard  # CSS grid layout


class TestPrecommitStatusCard:
    """Test the Pre-Commit Status metric card (Issue #154)."""

    def _write_config(self, path: Path, *, hook_count: int) -> Path:
        """Write a minimal .pre-commit-config.yaml with ``hook_count`` hooks."""
        repos = [
            {
                "repo": "local",
                "hooks": [{"id": f"hook-{i}"} for i in range(hook_count)],
            }
        ]
        config_path = path / ".pre-commit-config.yaml"
        config_path.write_text(yaml.dump({"repos": repos}), encoding="utf-8")
        return config_path

    def test_count_precommit_hooks_counts_all_hooks(self) -> None:
        """Hook count is the sum of hooks across every repo entry."""
        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / ".pre-commit-config.yaml"
            config_path.write_text(
                yaml.dump(
                    {
                        "repos": [
                            {"repo": "a", "hooks": [{"id": "x"}, {"id": "y"}]},
                            {"repo": "b", "hooks": [{"id": "z"}]},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            assert MetricsGenerator.count_precommit_hooks(config_path) == 3

    def test_count_precommit_hooks_missing_file_returns_zero(self) -> None:
        """A missing config file yields zero hooks (graceful degradation)."""
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / ".pre-commit-config.yaml"

            assert MetricsGenerator.count_precommit_hooks(missing) == 0

    def test_count_precommit_hooks_empty_config_returns_zero(self) -> None:
        """An empty or repo-less config yields zero hooks."""
        with TemporaryDirectory() as tmp:
            config_path = Path(tmp) / ".pre-commit-config.yaml"
            config_path.write_text("", encoding="utf-8")

            assert MetricsGenerator.count_precommit_hooks(config_path) == 0

    def test_count_precommit_hooks_malformed_yaml_returns_zero(self) -> None:
        """Malformed YAML degrades to zero hooks rather than raising."""
        with TemporaryDirectory() as tmp:
            config_path = Path(tmp) / ".pre-commit-config.yaml"
            config_path.write_text("repos: [unterminated", encoding="utf-8")

            assert MetricsGenerator.count_precommit_hooks(config_path) == 0

    def test_count_precommit_hooks_non_mapping_top_level_returns_zero(self) -> None:
        """A top-level list (not a mapping) yields zero hooks."""
        with TemporaryDirectory() as tmp:
            config_path = Path(tmp) / ".pre-commit-config.yaml"
            config_path.write_text("- just\n- a\n- list\n", encoding="utf-8")

            assert MetricsGenerator.count_precommit_hooks(config_path) == 0

    def test_count_precommit_hooks_ignores_malformed_repo_entries(self) -> None:
        """Non-dict repo entries and hookless repos contribute zero hooks."""
        with TemporaryDirectory() as tmp:
            config_path = Path(tmp) / ".pre-commit-config.yaml"
            config_path.write_text(
                yaml.dump(
                    {
                        "repos": [
                            "not-a-mapping",
                            {"repo": "no-hooks-key"},
                            {"repo": "string-hooks", "hooks": "oops"},
                            {"repo": "valid", "hooks": [{"id": "a"}, {"id": "b"}]},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            assert MetricsGenerator.count_precommit_hooks(config_path) == 2

    def test_module_level_count_precommit_hooks_is_canonical(self) -> None:
        """The public module-level helper counts hooks and the staticmethod delegates.

        ``count_precommit_hooks`` is the single canonical implementation
        (Issue #154 DRY consolidation); ``scripts/collect_metrics.py`` imports
        it instead of duplicating the logic. The generator staticmethod must
        return the same result for the same config.
        """
        with TemporaryDirectory() as tmp:
            config_path = Path(tmp) / ".pre-commit-config.yaml"
            config_path.write_text(
                yaml.dump(
                    {
                        "repos": [
                            {"repo": "a", "hooks": [{"id": "x"}, {"id": "y"}]},
                            {"repo": "b", "hooks": [{"id": "z"}]},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            assert count_precommit_hooks(config_path) == 3
            assert count_precommit_hooks(config_path) == (
                MetricsGenerator.count_precommit_hooks(config_path)
            )

    def test_precommit_card_is_first_card(self) -> None:
        """Pre-Commit Status card renders before the Code Coverage card."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=32,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "Pre-Commit Status" in dashboard
        assert dashboard.index("Pre-Commit Status") < dashboard.index("Code Coverage")

    def test_precommit_card_shows_total_hooks_threshold(self) -> None:
        """Threshold shows ``X/Y Hooks`` using the configured total."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=32,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "32/32 Hooks" in dashboard

    def test_precommit_card_has_value_and_status_ids(self) -> None:
        """Card exposes the DOM ids the JS uses to populate it."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=10,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert 'id="precommit-value"' in dashboard
        assert 'id="precommit-threshold"' in dashboard
        assert 'id="precommit-status"' in dashboard

    def test_precommit_js_color_codes_by_percentage(self) -> None:
        """JS applies green/yellow/red classes per the issue thresholds."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=32,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        # 100% -> pass (green); 90-99% -> warn (yellow); <90% -> fail (red)
        assert "precommit_status" in dashboard
        assert ">= 100" in dashboard
        assert ">= 90" in dashboard

    def test_precommit_card_renders_with_zero_total(self) -> None:
        """A zero hook total renders ``0/0 Hooks`` without crashing."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=0,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "0/0 Hooks" in dashboard

    def test_precommit_js_grays_unknown_status_before_percentage(self) -> None:
        """Zero-hooks/``unknown`` status maps to gray, not red FAILING.

        Regression for the no-data UX bug (Issue #154): a
        ``status: 'unknown'`` precommit card has ``percentage: 0.0`` which
        would fall through the ``>= 100``/``>= 90`` guards and render red
        FAILING. ``updatePrecommitStatus`` must branch on the ``status``
        field (and missing data) BEFORE the percentage thresholds and apply
        the gray ``status-unknown`` treatment, mirroring the other cards.
        """
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            precommit_hooks_total=32,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        # The unknown/no-data guard must short-circuit before the percentage
        # colour thresholds and use the gray status-unknown class.
        assert "precommit.status === 'unknown'" in dashboard
        assert "status-unknown" in dashboard
        guard = dashboard.index("precommit.status === 'unknown'")
        threshold = dashboard.index("if (percentage >= 100)")
        assert guard < threshold

    def test_dashboard_defines_status_unknown_css(self) -> None:
        """The gray ``status-unknown`` badge class is defined in the CSS."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert ".status-unknown {" in dashboard


class TestPrecommitStatusHelper:
    """Tests for the canonical ``precommit_status`` dict-builder (Issue #154)."""

    def test_passing_status_for_configured_hooks(self) -> None:
        """A positive hook count yields a 100% passing status."""
        assert precommit_status(32) == {
            "total_hooks": 32,
            "passing_hooks": 32,
            "percentage": 100.0,
            "status": "passing",
        }

    def test_unknown_status_for_zero_hooks(self) -> None:
        """Zero hooks (no config) yields the unknown/no-data status."""
        assert precommit_status(0) == {
            "total_hooks": 0,
            "passing_hooks": 0,
            "percentage": 0.0,
            "status": "unknown",
        }

    def test_passing_hooks_defaults_to_total(self) -> None:
        """``passing_hooks`` defaults to ``total_hooks`` when omitted."""
        result = precommit_status(10)
        assert result["passing_hooks"] == 10

    def test_partial_passing_yields_proportional_percentage(self) -> None:
        """An explicit passing count below total yields a partial percentage."""
        result = precommit_status(10, passing_hooks=9)
        assert result["passing_hooks"] == 9
        assert result["percentage"] == 90.0
        assert result["status"] == "passing"


class TestCountCIJobs:
    """Tests for the canonical ``count_ci_jobs`` helper (Issue #159)."""

    def test_counts_jobs_across_workflow_files(self) -> None:
        """Job count is the sum of jobs across every workflow file."""
        with TemporaryDirectory() as tmp:
            workflows = Path(tmp)
            (workflows / "ci.yml").write_text(
                yaml.dump({"jobs": {"lint": {}, "test": {}, "build": {}}}),
                encoding="utf-8",
            )
            (workflows / "deploy.yml").write_text(
                yaml.dump({"jobs": {"deploy": {}}}),
                encoding="utf-8",
            )

            assert count_ci_jobs(workflows) == 4

    def test_counts_yaml_extension_workflows(self) -> None:
        """Workflows using the ``.yaml`` extension are counted too."""
        with TemporaryDirectory() as tmp:
            workflows = Path(tmp)
            (workflows / "ci.yaml").write_text(
                yaml.dump({"jobs": {"test": {}}}),
                encoding="utf-8",
            )

            assert count_ci_jobs(workflows) == 1

    def test_missing_directory_returns_zero(self) -> None:
        """A missing workflows directory yields zero jobs (graceful)."""
        with TemporaryDirectory() as tmp:
            missing = Path(tmp) / ".github" / "workflows"

            assert count_ci_jobs(missing) == 0

    def test_malformed_yaml_contributes_zero(self) -> None:
        """Malformed workflow YAML degrades to zero rather than raising."""
        with TemporaryDirectory() as tmp:
            workflows = Path(tmp)
            (workflows / "broken.yml").write_text(
                "jobs: [unterminated", encoding="utf-8"
            )
            (workflows / "ok.yml").write_text(
                yaml.dump({"jobs": {"test": {}}}),
                encoding="utf-8",
            )

            assert count_ci_jobs(workflows) == 1

    def test_non_mapping_jobs_contributes_zero(self) -> None:
        """A workflow whose ``jobs`` is not a mapping contributes zero."""
        with TemporaryDirectory() as tmp:
            workflows = Path(tmp)
            (workflows / "list-jobs.yml").write_text(
                yaml.dump({"jobs": ["not", "a", "mapping"]}),
                encoding="utf-8",
            )
            (workflows / "no-jobs.yml").write_text(
                yaml.dump({"name": "no jobs key"}),
                encoding="utf-8",
            )
            (workflows / "scalar.yml").write_text("just a string", encoding="utf-8")

            assert count_ci_jobs(workflows) == 0

    def test_empty_directory_returns_zero(self) -> None:
        """An empty workflows directory yields zero jobs."""
        with TemporaryDirectory() as tmp:
            assert count_ci_jobs(Path(tmp)) == 0


class TestCIStatusHelper:
    """Tests for the canonical ``ci_status`` dict-builder (Issue #159)."""

    def test_all_jobs_passing_yields_passing_status(self) -> None:
        """All jobs succeeding yields a 100% passing status."""
        assert ci_status(7, 7) == {
            "total_jobs": 7,
            "passing_jobs": 7,
            "percentage": 100.0,
            "status": "passing",
        }

    def test_partial_passing_yields_failing_status(self) -> None:
        """Any failing job yields a failing status with a partial percentage."""
        result = ci_status(8, 6)
        assert result["total_jobs"] == 8
        assert result["passing_jobs"] == 6
        assert result["percentage"] == 75.0
        assert result["status"] == "failing"

    def test_unknown_status_when_passing_jobs_omitted(self) -> None:
        """Static counting (no pass/fail data) yields the unknown status."""
        assert ci_status(7) == {
            "total_jobs": 7,
            "passing_jobs": 0,
            "percentage": 0.0,
            "status": "unknown",
        }

    def test_unknown_status_for_zero_jobs(self) -> None:
        """Zero jobs (no workflows) yields the unknown/no-data status."""
        assert ci_status(0, 0) == {
            "total_jobs": 0,
            "passing_jobs": 0,
            "percentage": 0.0,
            "status": "unknown",
        }

    def test_run_url_included_when_provided(self) -> None:
        """``run_url`` is included in the dict when the API supplies one."""
        result = ci_status(7, 7, run_url="https://github.com/o/r/actions/runs/1")
        assert result["run_url"] == "https://github.com/o/r/actions/runs/1"

    def test_run_url_omitted_when_not_provided(self) -> None:
        """``run_url`` is absent when no workflow run URL is available."""
        assert "run_url" not in ci_status(7, 7)


class TestCIStatusCard:
    """Test the CI Status metric card (Issue #159)."""

    def test_ci_card_renders_between_precommit_and_coverage(self) -> None:
        """CI Status card renders at index 1: after Pre-Commit, before Coverage."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=7,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "CI Status" in dashboard
        assert dashboard.index("Pre-Commit Status") < dashboard.index("CI Status")
        assert dashboard.index("CI Status") < dashboard.index("Code Coverage")

    def test_ci_card_shows_total_jobs_threshold(self) -> None:
        """Threshold shows ``X/Y Jobs`` using the configured total."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=7,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "7/7 Jobs" in dashboard

    def test_ci_card_has_value_and_status_ids(self) -> None:
        """Card exposes the DOM ids the JS uses to populate it."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=5,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert 'id="ci-value"' in dashboard
        assert 'id="ci-threshold"' in dashboard
        assert 'id="ci-status"' in dashboard
        assert 'id="ci-status-badge"' in dashboard

    def test_ci_js_color_codes_by_percentage(self) -> None:
        """JS applies green/yellow/red classes per the issue thresholds."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=7,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        # 100% -> pass (green); 85-99% -> warn (yellow); <85% -> fail (red)
        assert "metrics.ci_status" in dashboard
        assert ">= 100" in dashboard
        assert ">= 85" in dashboard

    def test_ci_card_renders_with_zero_total(self) -> None:
        """A zero job total renders ``0/0 Jobs`` without crashing."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=0,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "0/0 Jobs" in dashboard

    def test_ci_js_grays_unknown_status_before_percentage(self) -> None:
        """Unknown CI status maps to gray N/A, not red FAILING.

        Mirrors the Issue #154 no-data guard: a ``status: 'unknown'``
        ci_status entry (static fallback or no workflow data) has
        ``percentage: 0.0`` which would fall through the percentage
        thresholds and render red FAILING. ``updateCIStatus`` must branch on
        the ``status`` field (and missing data) BEFORE the percentage
        thresholds and apply the gray ``status-unknown`` treatment.
        """
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            ci_jobs_total=7,
        )
        generator = MetricsGenerator(None, config)

        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "ci.status === 'unknown'" in dashboard
        guard = dashboard.index("ci.status === 'unknown'")
        threshold = dashboard.index("if (percentage >= 85)")
        assert guard < threshold

    def test_negative_ci_jobs_total_rejected(self) -> None:
        """A negative ``ci_jobs_total`` fails config validation."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            ci_jobs_total=-1,
        )

        with pytest.raises(ValueError, match="CI jobs total"):
            MetricsGenerator(None, config)


class TestCIIntegration:
    """Test CI integration configuration generation."""

    def test_ci_config_includes_github_actions(self) -> None:
        """Test that CI config includes GitHub Actions."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        ci_config = generator._generate_ci_integration()

        assert "github_actions" in ci_config

    def test_ci_config_includes_coverage_check(self) -> None:
        """Test that CI config includes coverage check."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=85,
        )
        generator = MetricsGenerator(None, config)

        ci_config = generator._generate_ci_integration()

        coverage_check = ci_config["github_actions"]["coverage_check"]
        assert coverage_check["name"] == "Coverage Check"
        assert "85" in coverage_check["run"]

    def test_ci_config_includes_complexity_check(self) -> None:
        """Test that CI config includes complexity check."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            complexity_threshold=12,
        )
        generator = MetricsGenerator(None, config)

        ci_config = generator._generate_ci_integration()

        complexity_check = ci_config["github_actions"]["complexity_check"]
        assert "12" in complexity_check["run"]

    def test_ci_config_python_includes_mutation(self) -> None:
        """Test that Python CI config includes mutation testing."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="py-app",
        )
        generator = MetricsGenerator(None, config)

        ci_config = generator._generate_ci_integration()

        assert "mutation_check" in ci_config["github_actions"]
        mutation_check = ci_config["github_actions"]["mutation_check"]
        assert "mutmut" in mutation_check["run"]
        assert "periodic" in mutation_check["notes"].lower()


class TestGenerateMethod:
    """Test main generate() method."""

    def test_generate_returns_complete_result(self) -> None:
        """Test that generate() returns all expected artifacts."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        result = generator.generate()

        assert "metrics_config" in result
        assert "sonarqube_config" in result
        assert "badges" in result
        assert "dashboard_template" in result
        assert "ci_config" in result

    def test_generate_metrics_config_is_dict(self) -> None:
        """Test that metrics_config is a dictionary."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        result = generator.generate()

        assert isinstance(result["metrics_config"], dict)
        assert "project" in result["metrics_config"]
        assert "language" in result["metrics_config"]
        assert "metrics" in result["metrics_config"]

    def test_generate_with_all_features_enabled(self) -> None:
        """Test generate() with all features enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="full-featured",
            enable_sonarqube=True,
            enable_badges=True,
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        result = generator.generate()

        assert result["sonarqube_config"] is not None
        assert result["badges"]
        assert result["dashboard_template"] is not None
        assert result["ci_config"]

    def test_generate_with_features_disabled(self) -> None:
        """Test generate() with optional features disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="minimal",
            enable_sonarqube=False,
            enable_badges=False,
            enable_dashboard=False,
        )
        generator = MetricsGenerator(None, config)

        result = generator.generate()

        assert result["sonarqube_config"] is None
        assert result["badges"] == []
        assert result["dashboard_template"] is None
        assert result["metrics_config"] is not None  # Always present


class TestFileWriting:
    """Test file writing methods."""

    def test_write_metrics_config(self) -> None:
        """Test writing metrics config to YAML file."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_metrics_config(output_dir)

            assert result_path.exists()
            assert result_path.name == "metrics.yml"

            # Verify YAML is valid
            content = yaml.safe_load(result_path.read_text())
            assert content["project"] == "test"
            assert content["language"] == "python"

    def test_write_sonarqube_config_enabled(self) -> None:
        """Test writing SonarQube config when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_sonarqube_config(output_dir)

            assert result_path is not None
            assert result_path.exists()
            assert result_path.name == "sonar-project.properties"

            content = result_path.read_text()
            assert "sonar.projectKey=test" in content

    def test_write_sonarqube_config_disabled(self) -> None:
        """Test that SonarQube config is not written when disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=False,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_sonarqube_config(output_dir)

            assert result_path is None

    def test_write_dashboard_enabled(self) -> None:
        """Test writing dashboard when enabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_dashboard(output_dir)

            assert result_path is not None
            assert result_path.exists()
            assert result_path.name == "dashboard.html"

            content = result_path.read_text()
            assert "<!DOCTYPE html>" in content

    def test_write_dashboard_disabled(self) -> None:
        """Test that dashboard is not written when disabled."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=False,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_dashboard(output_dir)

            assert result_path is None

    def test_write_badges(self) -> None:
        """Test writing badges to markdown file."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result_path = generator.write_badges(output_dir)

            assert result_path.exists()
            assert result_path.name == "badges.md"

            content = result_path.read_text()
            assert "# Quality Badges" in content
            assert "![" in content  # Badge markdown syntax

    def test_write_all(self) -> None:
        """Test writing all artifacts at once."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=True,
            enable_badges=True,
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            artifacts = generator.write_all(output_dir)

            # Check all expected artifacts
            assert "metrics" in artifacts
            assert "sonarqube" in artifacts
            assert "badges" in artifacts
            assert "dashboard" in artifacts

            # Verify files exist
            assert artifacts["metrics"].exists()
            assert artifacts["sonarqube"].exists()
            assert artifacts["badges"].exists()
            assert artifacts["dashboard"].exists()

    def test_write_all_minimal(self) -> None:
        """Test write_all with minimal configuration."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="minimal",
            enable_sonarqube=False,
            enable_badges=False,
            enable_dashboard=False,
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            artifacts = generator.write_all(output_dir)

            # Only metrics config should be present
            assert "metrics" in artifacts
            assert "sonarqube" not in artifacts
            assert "badges" not in artifacts
            assert "dashboard" not in artifacts

            assert artifacts["metrics"].exists()

    def test_write_creates_output_directory(self) -> None:
        """Test that write methods create output directory if missing."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
        )
        generator = MetricsGenerator(None, config)

        with TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir) / "nested" / "path"
            assert not output_dir.exists()

            result_path = generator.write_metrics_config(output_dir)

            assert output_dir.exists()
            assert result_path.exists()


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_zero_thresholds(self) -> None:
        """Test that zero thresholds are valid."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=0,
            branch_coverage_threshold=0,
            mutation_threshold=0,
        )

        generator = MetricsGenerator(None, config)
        metrics_config = generator._generate_metrics_config()

        assert metrics_config["metrics"]["code_coverage"]["threshold"] == 0
        assert metrics_config["metrics"]["branch_coverage"]["threshold"] == 0

    def test_hundred_percent_thresholds(self) -> None:
        """Test that 100% thresholds are valid."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="perfect",
            coverage_threshold=100,
            branch_coverage_threshold=100,
            mutation_threshold=100,
        )

        generator = MetricsGenerator(None, config)
        metrics_config = generator._generate_metrics_config()

        assert metrics_config["metrics"]["code_coverage"]["threshold"] == 100

    def test_special_characters_in_project_name(self) -> None:
        """Test project names with special characters (dots) are rejected."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="my-cool_project.v2",
        )

        with pytest.raises(ValueError, match="only alphanumeric"):
            MetricsGenerator(None, config)

    def test_all_languages_generate_valid_config(self) -> None:
        """Test that all supported languages generate valid configs."""
        for language in LANGUAGE_TOOLS:
            config = MetricsGenerationConfig(
                language=language,
                project_name="test",
            )

            generator = MetricsGenerator(None, config)
            result = generator.generate()

            assert result["metrics_config"]["language"] == language
            assert len(result["metrics_config"]["metrics"]) == 10


class TestMutationKillers:
    """Dedicated tests to kill mutation testing survivors.

    These tests ensure exact value assertions and comprehensive boundary testing.
    """

    def test_exact_validation_error_messages(self) -> None:
        """Test exact error messages for validation failures."""
        # Empty language
        config = MetricsGenerationConfig(language="", project_name="test")
        with pytest.raises(ValueError, match="Language cannot be empty"):
            MetricsGenerator(None, config)

        # Empty project name
        config2 = MetricsGenerationConfig(language="python", project_name="")
        with pytest.raises(ValueError, match="Project name cannot be empty"):
            MetricsGenerator(None, config2)

        # Unsupported language
        config3 = MetricsGenerationConfig(language="fortran", project_name="test")
        with pytest.raises(ValueError, match="Unsupported language: fortran"):
            MetricsGenerator(None, config3)

    def test_threshold_boundary_values(self) -> None:
        """Test exact boundary values for thresholds."""
        # Valid boundaries: 0 and 100
        config_min = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=0,
            branch_coverage_threshold=0,
            mutation_threshold=0,
        )
        generator_min = MetricsGenerator(None, config_min)
        assert generator_min.config.coverage_threshold == 0

        config_max = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=100,
            branch_coverage_threshold=100,
            mutation_threshold=100,
        )
        generator_max = MetricsGenerator(None, config_max)
        assert generator_max.config.coverage_threshold == 100

        # Test invalid threshold of negative one
        config_neg = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=-1,
        )
        with pytest.raises(
            ValueError, match="Coverage threshold must be between 0 and 100"
        ):
            MetricsGenerator(None, config_neg)

        # Test invalid threshold of one hundred and one
        config_over = MetricsGenerationConfig(
            language="python",
            project_name="test",
            coverage_threshold=101,
        )
        with pytest.raises(
            ValueError, match="Coverage threshold must be between 0 and 100"
        ):
            MetricsGenerator(None, config_over)

    def test_get_tool_exact_return_values(self) -> None:
        """Test exact return values from _get_tool_for_language."""
        config = MetricsGenerationConfig(language="python", project_name="test")
        generator = MetricsGenerator(None, config)

        # Exact tool names
        assert generator._get_tool_for_language("coverage") == "pytest-cov"
        assert generator._get_tool_for_language("mutation") == "mutmut"
        assert generator._get_tool_for_language("complexity") == "radon"
        assert generator._get_tool_for_language("documentation") == "pydocstyle"
        assert generator._get_tool_for_language("security") == "pip-audit"
        assert generator._get_tool_for_language("dependency_check") == "pip-audit"

        # Unknown returns exactly "unknown"
        assert generator._get_tool_for_language("nonexistent") == "unknown"
        assert generator._get_tool_for_language("") == "unknown"

    def test_boolean_flags_exact_values(self) -> None:
        """Test boolean flags have exact True/False values."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=True,
            enable_badges=False,
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)

        metrics_config = generator._generate_metrics_config()

        # Test exact boolean values
        assert metrics_config["metrics"]["code_coverage"]["enforce_in_ci"]
        assert not metrics_config["metrics"]["mutation_score"]["enforce_in_ci"]
        assert metrics_config["metrics"]["cognitive_complexity"]["enabled"]
        assert metrics_config["metrics"]["maintainability_index"]["enabled"]

    def test_none_vs_empty_string_vs_false(self) -> None:
        """Test distinction between None, empty string, and False."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_sonarqube=False,
            enable_badges=True,
        )
        generator = MetricsGenerator(None, config)

        result = generator.generate()

        # SonarQube disabled should be None (not empty string or False)
        assert result["sonarqube_config"] is None
        assert result["sonarqube_config"] != ""
        assert result["sonarqube_config"] is not False

        # Badges should be list (not None)
        assert result["badges"] is not None
        assert isinstance(result["badges"], list)


class TestDashboardNewCards:
    """Tests for the 4 new dashboard cards (Issue #204)."""

    def _get_dashboard(self) -> str:
        """Generate a dashboard with default config.

        Returns:
            Dashboard HTML string.
        """
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)
        dashboard = generator._generate_dashboard_template()
        assert dashboard is not None
        return dashboard

    def test_all_ten_card_ids_exist(self) -> None:
        """Test that all 10 metric card IDs exist in generated HTML."""
        dashboard = self._get_dashboard()

        expected_ids = [
            "coverage-value",
            "branch-value",
            "mutation-value",
            "complexity-value",
            "docs-value",
            "security-value",
            "maintainability-value",
            "lint-value",
            "typecheck-value",
            "tests-value",
        ]
        for card_id in expected_ids:
            assert card_id in dashboard, f"Missing card ID: {card_id}"

    def test_all_ten_status_ids_exist(self) -> None:
        """Test that all 10 status element IDs exist in generated HTML."""
        dashboard = self._get_dashboard()

        expected_ids = [
            "coverage-status",
            "branch-status",
            "mutation-status",
            "complexity-status",
            "docs-status",
            "security-status",
            "maintainability-status",
            "lint-status",
            "typecheck-status",
            "tests-status",
        ]
        for status_id in expected_ids:
            assert status_id in dashboard, f"Missing status ID: {status_id}"

    def test_maintainability_card_has_threshold(self) -> None:
        """Test maintainability card shows configured threshold."""
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
            maintainability_threshold=25,
        )
        generator = MetricsGenerator(None, config)
        dashboard = generator._generate_dashboard_template()

        assert dashboard is not None
        assert "≥25" in dashboard

    def test_lint_card_exists(self) -> None:
        """Test lint violations card exists in dashboard."""
        dashboard = self._get_dashboard()

        assert "Lint Violations" in dashboard
        assert "lint-value" in dashboard

    def test_typecheck_card_exists(self) -> None:
        """Test type errors card exists in dashboard."""
        dashboard = self._get_dashboard()

        assert "Type Errors" in dashboard
        assert "typecheck-value" in dashboard

    def test_tests_card_exists(self) -> None:
        """Test test count card exists in dashboard."""
        dashboard = self._get_dashboard()

        assert "Test Count" in dashboard
        assert "tests-value" in dashboard

    def test_mutation_card_exists(self) -> None:
        """Test mutation score card exists in dashboard (Issue #217)."""
        dashboard = self._get_dashboard()

        assert "Mutation Score" in dashboard
        assert "mutation-value" in dashboard

    def test_docs_card_exists(self) -> None:
        """Test documentation coverage card exists in dashboard (Issue #217)."""
        dashboard = self._get_dashboard()

        assert "Documentation Coverage" in dashboard
        assert "docs-value" in dashboard

    def test_dashboard_has_twelve_metric_cards(self) -> None:
        """Test dashboard has exactly 12 metric cards.

        Eight original quality cards plus the Pre-Commit Status card added
        at index 0 (Issue #154), the CI Status card added at index 1
        (Issue #159), and the re-added Mutation Score and Documentation
        Coverage cards (Issue #217).
        """
        dashboard = self._get_dashboard()

        # Count metric-card div occurrences
        card_count = dashboard.count('class="metric-card"')
        assert card_count == 12


class TestDashboardJavaScript:
    """Tests for JavaScript updateDashboard() handling of new metric keys."""

    def _get_dashboard(self) -> str:
        """Generate a dashboard with default config.

        Returns:
            Dashboard HTML string.
        """
        config = MetricsGenerationConfig(
            language="python",
            project_name="test",
            enable_dashboard=True,
        )
        generator = MetricsGenerator(None, config)
        dashboard = generator._generate_dashboard_template()
        assert dashboard is not None
        return dashboard

    def test_js_handles_maintainability_avg(self) -> None:
        """Test JavaScript handles maintainability_avg metric."""
        dashboard = self._get_dashboard()
        assert "metrics.maintainability_avg" in dashboard

    def test_js_handles_lint_violations(self) -> None:
        """Test JavaScript handles lint_violations metric."""
        dashboard = self._get_dashboard()
        assert "metrics.lint_violations" in dashboard

    def test_js_handles_type_errors(self) -> None:
        """Test JavaScript handles type_errors metric."""
        dashboard = self._get_dashboard()
        assert "metrics.type_errors" in dashboard

    def test_js_handles_tests_total(self) -> None:
        """Test JavaScript handles tests_total metric."""
        dashboard = self._get_dashboard()
        assert "metrics.tests_total" in dashboard

    def test_js_handles_tests_failed(self) -> None:
        """Test JavaScript handles tests_failed metric."""
        dashboard = self._get_dashboard()
        assert "metrics.tests_failed" in dashboard

    def test_js_handles_null_coverage(self) -> None:
        """Test JavaScript has null check for coverage (#212)."""
        dashboard = self._get_dashboard()
        assert "metrics.coverage === null" in dashboard

    def test_js_handles_null_branch_coverage(self) -> None:
        """Test JavaScript has null check for branch coverage (#212)."""
        dashboard = self._get_dashboard()
        assert "metrics.branch_coverage === null" in dashboard

    def test_js_handles_null_mutation_score(self) -> None:
        """Test JavaScript has null check for mutation score (#217).

        The null branch must pass 'N/A' (not 'NO DATA') so updateStatus
        maps it to the gray status-unknown state instead of red.
        """
        dashboard = self._get_dashboard()
        assert "metrics.mutation_score === null" in dashboard
        assert "updateStatus('mutation', 'N/A', false)" in dashboard

    def test_js_handles_null_docs_coverage(self) -> None:
        """Test JavaScript has null check for docs coverage (#217).

        The null branch must pass 'N/A' (not 'NO DATA') so updateStatus
        maps it to the gray status-unknown state instead of red.
        """
        dashboard = self._get_dashboard()
        assert "metrics.docs_coverage === null" in dashboard
        assert "updateStatus('docs', 'N/A', false)" in dashboard

    def test_js_handles_null_security_issues(self) -> None:
        """Test JavaScript has null check for security issues (#212)."""
        dashboard = self._get_dashboard()
        assert "metrics.security_issues === null" in dashboard

    def test_js_handles_null_maintainability(self) -> None:
        """Test JavaScript has null check for maintainability."""
        dashboard = self._get_dashboard()
        # Should have null check pattern
        assert "maintainability_avg === null" in dashboard

    def test_js_handles_null_lint(self) -> None:
        """Test JavaScript has null check for lint violations."""
        dashboard = self._get_dashboard()
        assert "lint_violations === null" in dashboard

    def test_js_handles_null_typecheck(self) -> None:
        """Test JavaScript has null check for type errors."""
        dashboard = self._get_dashboard()
        assert "type_errors === null" in dashboard

    def test_js_handles_null_tests(self) -> None:
        """Test JavaScript has null check for test count."""
        dashboard = self._get_dashboard()
        assert "tests_total === null" in dashboard
