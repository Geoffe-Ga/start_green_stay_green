"""Unit tests for CI Generator (Issue #10).

Comprehensive tests for CI pipeline generation covering:
- Initialization and validation
- Workflow generation for all supported languages
- YAML validation and structure checking
- Error handling and edge cases
- Language-specific configurations
- Static utility methods
"""

from pathlib import Path
from typing import Any
from unittest.mock import Mock

from jinja2 import UndefinedError
import pytest
import yaml

from start_green_stay_green.ai.orchestrator import AIOrchestrator
from start_green_stay_green.ai.orchestrator import GenerationError
from start_green_stay_green.ai.orchestrator import GenerationResult
from start_green_stay_green.ai.orchestrator import ModelConfig
from start_green_stay_green.ai.orchestrator import TokenUsage
from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.ci import CIWorkflow
from start_green_stay_green.generators.ci import LANGUAGE_CONFIGS
from start_green_stay_green.utils.rust import CARGO_AUDIT_VERSION
from start_green_stay_green.utils.rust import CARGO_LLVM_COV_VERSION
from start_green_stay_green.utils.rust import CARGO_MUTANTS_VERSION


class TestCIWorkflowDataClass:
    """Test CIWorkflow data class."""

    def test_ci_workflow_creation_with_all_fields(self) -> None:
        """Test creating CIWorkflow with all fields."""
        workflow = CIWorkflow(
            name="Test CI",
            content="test: content",
            language="python",
            is_valid=True,
            error_message=None,
        )
        assert workflow.name == "Test CI"
        assert workflow.content == "test: content"
        assert workflow.language == "python"
        assert workflow.is_valid
        assert workflow.error_message is None

    def test_ci_workflow_with_error_message(self) -> None:
        """Test CIWorkflow with error message."""
        workflow = CIWorkflow(
            name="Invalid CI",
            content="",
            language="python",
            is_valid=False,
            error_message="YAML parse error",
        )
        assert not workflow.is_valid
        assert workflow.error_message == "YAML parse error"

    def test_ci_workflow_is_immutable(self) -> None:
        """Test CIWorkflow is immutable (frozen dataclass)."""
        workflow = CIWorkflow(
            name="Test",
            content="content",
            language="python",
            is_valid=True,
        )
        with pytest.raises(AttributeError):
            workflow.name = "Modified"  # type: ignore[misc]

    def test_ci_workflow_supports_all_languages(self) -> None:
        """Test CIWorkflow can represent any language."""
        for lang in LANGUAGE_CONFIGS:
            workflow = CIWorkflow(
                name=f"{lang} CI",
                content="content",
                language=lang,
                is_valid=True,
            )
            assert workflow.language == lang


class TestCIGeneratorInitialization:
    """Test CIGenerator initialization and configuration."""

    def test_initialization_with_python(self) -> None:
        """Test CIGenerator initializes with Python language."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        assert generator.language == "python"
        assert generator.framework is None
        assert generator.test_framework == "pytest"
        assert generator.supported_versions == ["3.11", "3.12", "3.13"]
        assert generator.orchestrator is mock_orchestrator

    def test_initialization_with_typescript(self) -> None:
        """Test CIGenerator initializes with TypeScript language."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "typescript")

        assert generator.language == "typescript"
        assert generator.test_framework == "jest"
        assert generator.supported_versions == ["18", "20"]

    def test_initialization_case_insensitive(self) -> None:
        """Test CIGenerator accepts case-insensitive language names."""
        mock_orchestrator = Mock(spec=AIOrchestrator)

        for variant in ("PYTHON", "Python", "PyThOn"):
            generator = CIGenerator(mock_orchestrator, variant)
            assert generator.language == "python"

    def test_initialization_with_framework(self) -> None:
        """Test CIGenerator accepts optional framework parameter."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="FastAPI",
        )

        assert generator.framework == "FastAPI"

    def test_initialization_unsupported_language_raises_error(self) -> None:
        """Test CIGenerator rejects unsupported languages."""
        mock_orchestrator = Mock(spec=AIOrchestrator)

        with pytest.raises(ValueError, match="Unsupported language"):
            CIGenerator(mock_orchestrator, "cobol")

    def test_initialization_empty_language_raises_error(self) -> None:
        """Test CIGenerator rejects empty language string."""
        mock_orchestrator = Mock(spec=AIOrchestrator)

        with pytest.raises(ValueError, match="Unsupported language"):
            CIGenerator(mock_orchestrator, "")

    def test_initialization_all_supported_languages(self) -> None:
        """Test CIGenerator initializes with all supported languages."""
        mock_orchestrator = Mock(spec=AIOrchestrator)

        for lang in LANGUAGE_CONFIGS:
            generator = CIGenerator(mock_orchestrator, lang)
            assert generator.language == lang


class TestCIGeneratorStaticMethods:
    """Test CIGenerator static utility methods."""

    def test_get_supported_languages_returns_all_languages(self) -> None:
        """Test get_supported_languages returns all configured languages."""
        languages = CIGenerator.get_supported_languages()

        assert languages
        assert set(languages) == set(LANGUAGE_CONFIGS.keys())
        # Should be sorted
        assert languages == sorted(languages)

    def test_get_supported_languages_returns_copy(self) -> None:
        """Test get_supported_languages returns mutable list."""
        languages = CIGenerator.get_supported_languages()
        original_length = len(languages)

        # Mutating returned list shouldn't affect future calls
        languages.append("fake_language")
        assert len(CIGenerator.get_supported_languages()) == original_length

    def test_get_language_config_python(self) -> None:
        """Test get_language_config returns Python configuration."""
        config = CIGenerator.get_language_config("python")

        assert config["test_framework"] == "pytest"
        assert "ruff" in config["linters"]
        assert "bandit" in config["security_tools"]
        assert config["package_manager"] == "pip"

    def test_get_language_config_case_insensitive(self) -> None:
        """Test get_language_config accepts case-insensitive language names."""
        for variant in ("PYTHON", "Python", "PyThOn"):
            config = CIGenerator.get_language_config(variant)
            assert config["test_framework"] == "pytest"

    def test_get_language_config_unsupported_raises_error(self) -> None:
        """Test get_language_config rejects unsupported languages."""
        with pytest.raises(ValueError, match="Unsupported language"):
            CIGenerator.get_language_config("cobol")

    def test_get_language_config_returns_copy(self) -> None:
        """Test get_language_config returns independent copy."""
        config1 = CIGenerator.get_language_config("python")
        config1["custom_field"] = "value"

        config2 = CIGenerator.get_language_config("python")
        assert "custom_field" not in config2

    def test_language_configs_all_have_required_fields(self) -> None:
        """Test all language configs have required fields."""
        required_fields = {
            "test_framework",
            "linters",
            "formatters",
            "security_tools",
            "supported_versions",
            "package_manager",
        }

        for lang, config in LANGUAGE_CONFIGS.items():
            assert set(config.keys()) == required_fields, f"Missing fields in {lang}"
            assert isinstance(config["test_framework"], str)
            assert isinstance(config["linters"], list)
            assert isinstance(config["formatters"], list)
            assert isinstance(config["security_tools"], list)
            assert isinstance(config["supported_versions"], list)
            assert isinstance(config["package_manager"], str)


class TestCIGeneratorContextBuilding:
    """Test context building for AI generation."""

    def test_build_generation_context_python(self) -> None:
        """Test context building for Python language."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        context = generator._build_generation_context(LANGUAGE_CONFIGS["python"])

        assert "PYTHON" in context
        assert "pytest" in context
        assert "ruff" in context
        assert "bandit" in context
        assert "3.11" in context
        assert "pip" in context

    def test_build_generation_context_includes_quality_standards(
        self,
    ) -> None:
        """Test context includes quality standards."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        context = generator._build_generation_context(LANGUAGE_CONFIGS["python"])

        assert "Code Coverage" in context
        assert "90%" in context
        assert "Mutation Score" in context

    def test_build_generation_context_includes_framework_when_provided(
        self,
    ) -> None:
        """Test context includes framework information."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="Django",
        )

        context = generator._build_generation_context(LANGUAGE_CONFIGS["python"])

        assert "Django" in context

    def test_build_generation_context_omits_framework_when_not_provided(
        self,
    ) -> None:
        """Test context omits framework section when not provided."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        context = generator._build_generation_context(LANGUAGE_CONFIGS["python"])

        # Check Framework: line doesn't appear
        # (avoid false positive from "Test Framework:")
        assert "\nFramework: " not in context


class TestCIGeneratorValidation:
    """Test YAML validation and parsing."""

    def _create_minimal_valid_workflow(self) -> str:
        """Create a minimal valid GitHub Actions workflow."""
        return """name: Test CI
on:
  push:
    branches: [main]
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
"""

    def test_validate_valid_workflow(self) -> None:
        """Test validation passes for valid workflow."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow = generator._validate_and_parse(self._create_minimal_valid_workflow())

        assert workflow.is_valid
        assert workflow.error_message is None
        assert workflow.name == "Test CI"
        assert workflow.language == "python"

    def test_validate_invalid_yaml_raises_error(self) -> None:
        """Test validation fails for invalid YAML."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        with pytest.raises(ValueError, match="Invalid YAML"):
            generator._validate_and_parse("not: valid: yaml: [syntax")

    def test_validate_not_dict_raises_error(self) -> None:
        """Test validation fails when YAML is not a dictionary."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        with pytest.raises(ValueError, match="YAML dictionary"):
            generator._validate_and_parse("- item1\n- item2")

    def test_validate_missing_name_raises_error(self) -> None:
        """Test validation fails when 'name' field is missing."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
"""
        with pytest.raises(ValueError, match="'name' field"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_missing_jobs_raises_error(self) -> None:
        """Test validation fails when 'jobs' field is missing."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = "name: Test CI\non: push"

        with pytest.raises(ValueError, match="'jobs' field"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_jobs_not_dict_raises_error(self) -> None:
        """Test validation fails when jobs is not a dictionary."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """name: Test CI
on: push
jobs:
  - item1
  - item2
"""
        with pytest.raises(ValueError, match="Jobs must be a dictionary"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_missing_required_jobs_raises_error(self) -> None:
        """Test validation fails when required jobs are missing."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """name: Test CI
on: push
jobs:
  other:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
"""
        with pytest.raises(ValueError, match="missing required jobs"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_workflow_with_quality_job_only(self) -> None:
        """Test validation accepts workflow with only quality job.

        This matches the pattern in reference/ci/python.yml where tests
        are run within the quality job, not as a separate job.

        Fixes Issue #165: AI-generated workflows follow reference pattern.
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        # Workflow with only quality job (like reference/ci/python.yml)
        workflow_yaml = """name: Python Quality Checks
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Run tests
        run: pytest --cov=src
  complexity:
    runs-on: ubuntu-latest
    steps:
      - name: Check complexity
        run: radon cc src/
"""
        # Should NOT raise - quality job is present with test steps
        workflow = generator._validate_and_parse(workflow_yaml)
        assert workflow.is_valid
        assert workflow.name == "Python Quality Checks"

    def test_validate_quality_job_missing_steps_raises_error(
        self,
    ) -> None:
        """Test validation fails when quality job has no steps."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """name: Test CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
"""
        with pytest.raises(ValueError, match="Quality job must have"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_test_job_missing_steps_raises_error(self) -> None:
        """Test validation fails when test job has no steps."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """name: Test CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
  test:
    runs-on: ubuntu-latest
"""
        with pytest.raises(ValueError, match="Test job must have"):
            generator._validate_and_parse(workflow_yaml)

    def test_validate_empty_steps_raises_error(self) -> None:
        """Test validation fails when steps list is empty."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow_yaml = """name: Test CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps: []
  test:
    runs-on: ubuntu-latest
    steps: []
"""
        with pytest.raises(ValueError, match="must have at least one step"):
            generator._validate_and_parse(workflow_yaml)


class TestCIGeneratorGeneration:
    """Test workflow generation with mocked AI."""

    def _create_mock_orchestrator(
        self,
        return_content: str,
    ) -> Mock:
        """Create a mock orchestrator with predefined response."""
        mock_orchestrator = Mock(spec=AIOrchestrator)

        mock_result = GenerationResult(
            content=return_content,
            format="yaml",
            token_usage=TokenUsage(input_tokens=100, output_tokens=50),
            model=ModelConfig.SONNET,
            message_id="msg_test",
        )

        mock_orchestrator.generate.return_value = mock_result
        return mock_orchestrator

    def _create_minimal_valid_workflow(self) -> str:
        """Create a minimal valid GitHub Actions workflow."""
        return """name: Test CI
on:
  push:
    branches: [main]
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
"""

    def test_generate_workflow_python(self) -> None:
        """Test workflow generation for Python."""
        mock_orchestrator = self._create_mock_orchestrator(
            self._create_minimal_valid_workflow()
        )
        generator = CIGenerator(mock_orchestrator, "python")

        workflow = generator.generate_workflow()

        assert workflow.is_valid
        assert workflow.language == "python"
        assert workflow.name == "Test CI"
        assert mock_orchestrator.generate.called

    def test_generate_workflow_calls_orchestrator(self) -> None:
        """Test generate_workflow calls AI orchestrator."""
        mock_orchestrator = self._create_mock_orchestrator(
            self._create_minimal_valid_workflow()
        )
        generator = CIGenerator(mock_orchestrator, "python")

        generator.generate_workflow()

        # Verify orchestrator was called
        mock_orchestrator.generate.assert_called_once()
        call_args = mock_orchestrator.generate.call_args

        # Verify correct format was requested
        assert call_args.kwargs["output_format"] == "yaml"

        # Verify prompt contains language information
        prompt = call_args.kwargs["prompt"]
        assert "PYTHON" in prompt or "python" in prompt

    def test_generate_workflow_with_framework(self) -> None:
        """Test workflow generation includes framework information."""
        mock_orchestrator = self._create_mock_orchestrator(
            self._create_minimal_valid_workflow()
        )
        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="FastAPI",
        )

        generator.generate_workflow()

        # Verify framework was included in prompt
        prompt = mock_orchestrator.generate.call_args.kwargs["prompt"]
        assert "FastAPI" in prompt

    def test_generate_method_returns_dict(self) -> None:
        """Test generate method returns dictionary with expected keys."""
        mock_orchestrator = self._create_mock_orchestrator(
            self._create_minimal_valid_workflow()
        )
        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="Django",
        )

        result = generator.generate()

        assert isinstance(result, dict)
        assert "workflow" in result
        assert "language" in result
        assert "framework" in result
        assert result["language"] == "python"
        assert result["framework"] == "Django"
        assert isinstance(result["workflow"], CIWorkflow)

    def test_generate_workflow_preserves_content(self) -> None:
        """Test generated workflow preserves original YAML content."""
        original_yaml = self._create_minimal_valid_workflow()
        mock_orchestrator = self._create_mock_orchestrator(original_yaml)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow = generator.generate_workflow()

        assert workflow.content == original_yaml


class TestCIGeneratorErrorHandling:
    """Test error handling in CI generator."""

    def test_generate_workflow_orchestrator_error(self) -> None:
        """Test generate_workflow propagates orchestrator errors."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        mock_orchestrator.generate.side_effect = GenerationError("API failed")

        generator = CIGenerator(mock_orchestrator, "python")

        with pytest.raises(GenerationError):
            generator.generate_workflow()

    def test_generate_workflow_invalid_yaml_raises_error(self) -> None:
        """Test generate_workflow handles invalid AI output."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        mock_orchestrator.generate.return_value = GenerationResult(
            content="invalid: yaml: [",
            format="yaml",
            token_usage=TokenUsage(input_tokens=10, output_tokens=5),
            model=ModelConfig.SONNET,
            message_id="msg_test",
        )

        generator = CIGenerator(mock_orchestrator, "python")

        with pytest.raises(ValueError, match="Invalid YAML"):
            generator.generate_workflow()


class TestCIGeneratorAllLanguages:
    """Test CI generation works for all supported languages."""

    def _create_minimal_valid_workflow(self) -> str:
        """Create a minimal valid GitHub Actions workflow."""
        return """name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: echo quality
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
"""

    @pytest.mark.parametrize(
        "language",
        [
            "python",
            "typescript",
            "go",
            "rust",
            "java",
            "csharp",
            "ruby",
            "swift",
        ],
    )
    def test_generate_workflow_all_languages(
        self,
        language: str,
    ) -> None:
        """Test workflow generation works for all languages."""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        mock_orchestrator.generate.return_value = GenerationResult(
            content=self._create_minimal_valid_workflow(),
            format="yaml",
            token_usage=TokenUsage(input_tokens=100, output_tokens=50),
            model=ModelConfig.SONNET,
            message_id="msg_test",
        )

        generator = CIGenerator(mock_orchestrator, language)
        workflow = generator.generate_workflow()

        assert workflow.is_valid
        assert workflow.language == language


class TestMutationKillers:
    """Targeted mutation tests to achieve 80%+ mutation score.

    These tests verify exact values, boundaries, and logic conditions
    to ensure mutations are caught.
    """

    def _create_minimal_valid_workflow(self) -> str:
        """Create a minimal valid GitHub Actions workflow."""
        return """name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
"""

    def test_ci_workflow_is_valid_exact_value(self) -> None:
        """Test CIWorkflow.is_valid is exactly True when valid.

        Kills mutations: True → False, is_valid → not is_valid
        """
        workflow = CIWorkflow(
            name="Test",
            content="content",
            language="python",
            is_valid=True,
        )
        assert workflow.is_valid
        assert workflow.is_valid

    def test_ci_workflow_error_message_none_when_valid(self) -> None:
        """Test error_message is None when valid.

        Kills mutations: None → "", is_valid → False
        """
        workflow = CIWorkflow(
            name="Test",
            content="content",
            language="python",
            is_valid=True,
        )
        assert workflow.error_message is None
        assert workflow.error_message != ""

    def test_initialization_language_lowercasing_exact(self) -> None:
        """Test language is exactly lowercased.

        Kills mutations in case conversion logic.
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)

        variants = {
            "PYTHON": "python",
            "Python": "python",
            "PyThOn": "python",
            "python": "python",
        }

        for input_lang, expected in variants.items():
            generator = CIGenerator(mock_orchestrator, input_lang)
            assert generator.language == expected
            assert generator.language != input_lang.upper()

    def test_language_config_not_supported_exact_error(self) -> None:
        """Test exact error for unsupported language.

        Kills mutations in error message construction.
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)

        with pytest.raises(ValueError, match=r"Unsupported language.*cobol"):
            CIGenerator(mock_orchestrator, "cobol")

    def test_framework_stored_as_provided(self) -> None:
        """Test framework is stored exactly as provided.

        Kills mutations in field assignment.
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)

        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="FastAPI",
        )
        assert generator.framework == "FastAPI"
        assert generator.framework != "fastapi"

        generator_no_framework = CIGenerator(mock_orchestrator, "python")
        assert generator_no_framework.framework is None

    def test_supported_languages_are_sorted(self) -> None:
        """Test get_supported_languages returns exactly sorted list.

        Kills mutations: sorted → unsorted, list.sort() removed
        """
        languages = CIGenerator.get_supported_languages()
        expected = sorted(LANGUAGE_CONFIGS.keys())

        assert languages == expected
        assert languages[0] <= languages[-1]  # First <= Last when sorted

    def test_language_config_returns_independent_copy(self) -> None:
        """Test get_language_config returns independent copy.

        Kills mutations: deepcopy removal, shallow copy → reference
        """
        config1 = CIGenerator.get_language_config("python")
        config1["modified"] = True

        config2 = CIGenerator.get_language_config("python")
        assert "modified" not in config2

    def test_required_jobs_validation_exact_set(self) -> None:
        """Test validation checks for EXACT required jobs.

        Kills mutations: required_jobs set → different set,
        set operations changed

        Updated for Issue #165: Only 'quality' job is required now.
        Tests can be run within the quality job (like reference workflows).
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        # Should accept workflow with quality and test
        valid_yaml = """name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: test
  test:
    runs-on: ubuntu-latest
    steps:
      - run: test
"""
        workflow = generator._validate_and_parse(valid_yaml)
        assert workflow.is_valid

        # Should also accept workflow with only quality (test is optional)
        quality_only = """name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: test
"""
        workflow = generator._validate_and_parse(quality_only)
        assert workflow.is_valid

        # Should reject workflow with neither quality nor test
        no_required_jobs = """name: CI
on: push
jobs:
  other:
    runs-on: ubuntu-latest
    steps:
      - run: test
"""
        with pytest.raises(ValueError, match="missing required jobs"):
            generator._validate_and_parse(no_required_jobs)

    def test_is_valid_flag_exact_true_when_successful(self) -> None:
        """Test is_valid is exactly True on successful validation.

        Kills mutations: is_valid = True → False
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        valid_yaml = """name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: test
  test:
    runs-on: ubuntu-latest
    steps:
      - run: test
"""
        workflow = generator._validate_and_parse(valid_yaml)

        assert workflow.is_valid
        assert workflow.is_valid
        assert workflow.is_valid

    def test_parse_yaml_safe_load_used(self) -> None:
        """Test yaml.safe_load is used (not unsafe load).

        Kills mutations: safe_load → load
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        # safe_load prevents code injection
        with pytest.raises(ValueError, match="Invalid YAML"):
            generator._validate_and_parse("!!python/object/new:os.system ['id']")

    def test_generate_returns_dict_with_exact_keys(self) -> None:
        """Test generate returns dict with exactly expected keys.

        Kills mutations in return value construction.
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        mock_orchestrator.generate.return_value = GenerationResult(
            content="""name: CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: test
  test:
    runs-on: ubuntu-latest
    steps:
      - run: test
""",
            format="yaml",
            token_usage=TokenUsage(input_tokens=100, output_tokens=50),
            model=ModelConfig.SONNET,
            message_id="msg_test",
        )

        generator = CIGenerator(
            mock_orchestrator,
            "python",
            framework="FastAPI",
        )
        result = generator.generate()

        expected_keys = {"workflow", "language", "framework"}
        assert set(result.keys()) == expected_keys
        assert result["language"] == "python"
        assert result["framework"] == "FastAPI"

    def test_get_language_config_case_lowercased(self) -> None:
        """Test get_language_config lowercases input.

        Kills mutations: .lower() removed
        """
        config_lower = CIGenerator.get_language_config("python")
        config_upper = CIGenerator.get_language_config("PYTHON")

        assert config_lower == config_upper
        assert config_lower["test_framework"] == "pytest"

    def test_orchestrator_field_is_parent_class_attribute(self) -> None:
        """Test orchestrator is inherited from BaseGenerator.

        Kills mutations: BaseGenerator inheritance removed
        """
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        # Should be inherited from BaseGenerator
        assert hasattr(generator, "orchestrator")
        assert generator.orchestrator is mock_orchestrator

    def test_workflow_content_exact_preservation(self) -> None:
        """Test workflow content is preserved exactly.

        Kills mutations: content modification, trimming, etc.
        """
        original_content = """name: Test CI
on: push
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - run: test
  test:
    runs-on: ubuntu-latest
    steps:
      - run: test
"""
        mock_orchestrator = Mock(spec=AIOrchestrator)
        generator = CIGenerator(mock_orchestrator, "python")

        workflow = generator._validate_and_parse(original_content)

        assert workflow.content == original_content
        # Should have exact whitespace preservation
        assert workflow.content.count("\n") == original_content.count("\n")

    # LANGUAGE_CONFIGS Exact Value Tests - Python
    def test_python_test_framework_exact(self) -> None:
        """Test Python test_framework is exactly pytest."""
        assert LANGUAGE_CONFIGS["python"]["test_framework"] == "pytest"

    def test_python_linters_exact(self) -> None:
        """Test Python linters list is exact."""
        assert LANGUAGE_CONFIGS["python"]["linters"] == ["ruff", "pylint", "mypy"]

    def test_python_formatters_exact(self) -> None:
        """Test Python formatters list is exact."""
        assert LANGUAGE_CONFIGS["python"]["formatters"] == ["black", "ruff"]

    def test_python_security_tools_exact(self) -> None:
        """Test Python security_tools list is exact."""
        assert LANGUAGE_CONFIGS["python"]["security_tools"] == ["bandit", "pip-audit"]

    def test_python_supported_versions_exact(self) -> None:
        """Test Python supported_versions list is exact."""
        expected = ["3.11", "3.12", "3.13"]
        assert LANGUAGE_CONFIGS["python"]["supported_versions"] == expected

    def test_python_package_manager_exact(self) -> None:
        """Test Python package_manager is exactly pip."""
        assert LANGUAGE_CONFIGS["python"]["package_manager"] == "pip"

    # LANGUAGE_CONFIGS Exact Value Tests - TypeScript
    def test_typescript_test_framework_exact(self) -> None:
        """Test TypeScript test_framework is exactly jest."""
        assert LANGUAGE_CONFIGS["typescript"]["test_framework"] == "jest"

    def test_typescript_linters_exact(self) -> None:
        """Test TypeScript linters list is exact."""
        assert LANGUAGE_CONFIGS["typescript"]["linters"] == ["eslint", "tsc"]

    def test_typescript_formatters_exact(self) -> None:
        """Test TypeScript formatters list is exact."""
        assert LANGUAGE_CONFIGS["typescript"]["formatters"] == ["prettier", "eslint"]

    def test_typescript_security_tools_exact(self) -> None:
        """Test TypeScript security_tools list is exact."""
        assert LANGUAGE_CONFIGS["typescript"]["security_tools"] == ["npm_audit", "snyk"]

    def test_typescript_supported_versions_exact(self) -> None:
        """Test TypeScript supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["typescript"]["supported_versions"] == ["18", "20"]

    def test_typescript_package_manager_exact(self) -> None:
        """Test TypeScript package_manager is exactly npm."""
        assert LANGUAGE_CONFIGS["typescript"]["package_manager"] == "npm"

    # LANGUAGE_CONFIGS Exact Value Tests - Go
    def test_go_test_framework_exact(self) -> None:
        """Test Go test_framework is exactly go_test."""
        assert LANGUAGE_CONFIGS["go"]["test_framework"] == "go_test"

    def test_go_linters_exact(self) -> None:
        """Test Go linters list is exact."""
        assert LANGUAGE_CONFIGS["go"]["linters"] == ["golangci-lint"]

    def test_go_formatters_exact(self) -> None:
        """Test Go formatters list is exact."""
        assert LANGUAGE_CONFIGS["go"]["formatters"] == ["gofmt", "goimports"]

    def test_go_security_tools_exact(self) -> None:
        """Test Go security_tools list is exact."""
        assert LANGUAGE_CONFIGS["go"]["security_tools"] == ["govulncheck"]

    def test_go_supported_versions_exact(self) -> None:
        """Test Go supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["go"]["supported_versions"] == ["1.26", "1.27"]

    def test_go_package_manager_exact(self) -> None:
        """Test Go package_manager is exactly go_modules."""
        assert LANGUAGE_CONFIGS["go"]["package_manager"] == "go_modules"

    # LANGUAGE_CONFIGS Exact Value Tests - Rust
    def test_rust_test_framework_exact(self) -> None:
        """Test Rust test_framework is exactly cargo_test."""
        assert LANGUAGE_CONFIGS["rust"]["test_framework"] == "cargo_test"

    def test_rust_linters_exact(self) -> None:
        """Test Rust linters list is exact."""
        assert LANGUAGE_CONFIGS["rust"]["linters"] == ["clippy"]

    def test_rust_formatters_exact(self) -> None:
        """Test Rust formatters list is exact."""
        assert LANGUAGE_CONFIGS["rust"]["formatters"] == ["rustfmt"]

    def test_rust_security_tools_exact(self) -> None:
        """Test Rust security_tools list is exact."""
        assert LANGUAGE_CONFIGS["rust"]["security_tools"] == ["cargo_audit"]

    def test_rust_supported_versions_exact(self) -> None:
        """Test Rust supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["rust"]["supported_versions"] == ["1.101"]

    def test_rust_package_manager_exact(self) -> None:
        """Test Rust package_manager is exactly cargo."""
        assert LANGUAGE_CONFIGS["rust"]["package_manager"] == "cargo"

    # LANGUAGE_CONFIGS Exact Value Tests - Java
    def test_java_test_framework_exact(self) -> None:
        """Test Java test_framework is exactly junit."""
        assert LANGUAGE_CONFIGS["java"]["test_framework"] == "junit"

    def test_java_linters_exact(self) -> None:
        """Test Java linters list is exact."""
        assert LANGUAGE_CONFIGS["java"]["linters"] == ["checkstyle"]

    def test_java_formatters_exact(self) -> None:
        """Test Java formatters list is exact."""
        assert LANGUAGE_CONFIGS["java"]["formatters"] == ["google-java-format"]

    def test_java_security_tools_exact(self) -> None:
        """Test Java security_tools list is exact."""
        assert LANGUAGE_CONFIGS["java"]["security_tools"] == [
            "spotbugs",
            "osv-scanner",
        ]

    def test_java_supported_versions_exact(self) -> None:
        """Test Java supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["java"]["supported_versions"] == ["21", "25"]

    def test_java_package_manager_exact(self) -> None:
        """Test Java package_manager is exactly maven."""
        assert LANGUAGE_CONFIGS["java"]["package_manager"] == "maven"

    # LANGUAGE_CONFIGS Exact Value Tests - C#
    def test_csharp_test_framework_exact(self) -> None:
        """Test C# test_framework is exactly xunit."""
        assert LANGUAGE_CONFIGS["csharp"]["test_framework"] == "xunit"

    def test_csharp_linters_exact(self) -> None:
        """Test C# linters list is exact."""
        assert LANGUAGE_CONFIGS["csharp"]["linters"] == ["roslyn"]

    def test_csharp_formatters_exact(self) -> None:
        """Test C# formatters list is exact."""
        assert LANGUAGE_CONFIGS["csharp"]["formatters"] == ["dotnet_format"]

    def test_csharp_security_tools_exact(self) -> None:
        """Test C# security_tools list is exact."""
        assert LANGUAGE_CONFIGS["csharp"]["security_tools"] == ["security_code_scan"]

    def test_csharp_supported_versions_exact(self) -> None:
        """Test C# supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["csharp"]["supported_versions"] == ["10.0"]

    def test_csharp_package_manager_exact(self) -> None:
        """Test C# package_manager is exactly nuget."""
        assert LANGUAGE_CONFIGS["csharp"]["package_manager"] == "nuget"

    # LANGUAGE_CONFIGS Exact Value Tests - Ruby
    def test_ruby_test_framework_exact(self) -> None:
        """Test Ruby test_framework is exactly rspec."""
        assert LANGUAGE_CONFIGS["ruby"]["test_framework"] == "rspec"

    def test_ruby_linters_exact(self) -> None:
        """Test Ruby linters list is exact."""
        assert LANGUAGE_CONFIGS["ruby"]["linters"] == ["rubocop"]

    def test_ruby_formatters_exact(self) -> None:
        """Test Ruby formatters list is exact."""
        assert LANGUAGE_CONFIGS["ruby"]["formatters"] == ["rubocop"]

    def test_ruby_security_tools_exact(self) -> None:
        """Test Ruby security_tools list is exact.

        bundler-audit owns the generated security gate (#373); Brakeman
        is Rails-specific and errors on the plain-Ruby scaffold, so it
        must not be advertised as wired tooling.
        """
        assert LANGUAGE_CONFIGS["ruby"]["security_tools"] == ["bundler-audit"]

    def test_ruby_supported_versions_exact(self) -> None:
        """Test Ruby supported_versions list is exact.

        3.1 and 3.2 reached upstream EOL; 3.3/3.4 are the maintained
        lines (verified against ruby-lang.org, 2026-06).
        """
        assert LANGUAGE_CONFIGS["ruby"]["supported_versions"] == ["3.3", "3.4"]

    def test_ruby_package_manager_exact(self) -> None:
        """Test Ruby package_manager is exactly bundler."""
        assert LANGUAGE_CONFIGS["ruby"]["package_manager"] == "bundler"

    # LANGUAGE_CONFIGS Exact Value Tests - Swift
    def test_swift_test_framework_exact(self) -> None:
        """Test Swift test_framework is exactly xctest."""
        assert LANGUAGE_CONFIGS["swift"]["test_framework"] == "xctest"

    def test_swift_linters_exact(self) -> None:
        """Test Swift linters list is exact."""
        assert LANGUAGE_CONFIGS["swift"]["linters"] == ["swiftlint"]

    def test_swift_formatters_exact(self) -> None:
        """Test Swift formatters list is exact."""
        assert LANGUAGE_CONFIGS["swift"]["formatters"] == ["swift-format"]

    def test_swift_security_tools_exact(self) -> None:
        """Test Swift security_tools list is exact.

        SwiftLint serves security duty too but is listed only under
        linters so tool-install consumers don't double-install it.
        """
        expected = ["gitleaks", "osv-scanner", "periphery"]
        assert LANGUAGE_CONFIGS["swift"]["security_tools"] == expected

    def test_swift_supported_versions_exact(self) -> None:
        """Test Swift supported_versions list is exact."""
        assert LANGUAGE_CONFIGS["swift"]["supported_versions"] == ["6.3", "6.4"]

    def test_swift_package_manager_exact(self) -> None:
        """Test Swift package_manager is exactly spm."""
        assert LANGUAGE_CONFIGS["swift"]["package_manager"] == "spm"

    # LANGUAGE_CONFIGS Exact Value Tests - Kotlin
    def test_kotlin_test_framework_exact(self) -> None:
        """Test Kotlin test_framework is exactly junit."""
        assert LANGUAGE_CONFIGS["kotlin"]["test_framework"] == "junit"

    def test_kotlin_linters_exact(self) -> None:
        """Test Kotlin linters list is exact."""
        assert LANGUAGE_CONFIGS["kotlin"]["linters"] == ["ktlint", "detekt"]

    def test_kotlin_formatters_exact(self) -> None:
        """Test Kotlin formatters list is exact.

        ktlint genuinely is both a linter and a formatter (like ruff,
        eslint, and rubocop in the other configs), so it appears in both
        lists; that is established precedent, unlike double-listing a
        tool under security_tools (the Swift PR #414 lesson).
        """
        assert LANGUAGE_CONFIGS["kotlin"]["formatters"] == ["ktlint"]

    def test_kotlin_security_tools_exact(self) -> None:
        """Test Kotlin security_tools list is exact.

        detekt's potential-bugs rules serve security duty too but it is
        listed only under linters so tool-install consumers don't
        double-install it (the Swift PR #414 review lesson).
        """
        expected = ["gitleaks", "osv-scanner"]
        assert LANGUAGE_CONFIGS["kotlin"]["security_tools"] == expected

    def test_kotlin_supported_versions_exact(self) -> None:
        """Test Kotlin supported_versions is the JDK that runs Gradle.

        The Kotlin version is pinned by the generated root
        build.gradle.kts, a project decision and not a CI input.
        """
        assert LANGUAGE_CONFIGS["kotlin"]["supported_versions"] == ["21"]

    def test_kotlin_package_manager_exact(self) -> None:
        """Test Kotlin package_manager is exactly gradle."""
        assert LANGUAGE_CONFIGS["kotlin"]["package_manager"] == "gradle"

    # LANGUAGE_CONFIGS Exact Value Tests - C/C++
    def test_cpp_test_framework_exact(self) -> None:
        """Test cpp test_framework is exactly catch2.

        The epic text named GoogleTest, but the #361 foundation chose
        Catch2 (conanfile.txt pins catch2/3.x and the scaffolded tests
        use Catch2 macros), so CI stays consistent with what the
        generated project actually builds.
        """
        assert LANGUAGE_CONFIGS["cpp"]["test_framework"] == "catch2"

    def test_cpp_linters_exact(self) -> None:
        """Test cpp linters list is exact."""
        assert LANGUAGE_CONFIGS["cpp"]["linters"] == ["clang-tidy", "cppcheck"]

    def test_cpp_formatters_exact(self) -> None:
        """Test cpp formatters list is exact."""
        assert LANGUAGE_CONFIGS["cpp"]["formatters"] == ["clang-format"]

    def test_cpp_security_tools_exact(self) -> None:
        """Test cpp security_tools list is exact.

        cppcheck and clang-tidy's clang-analyzer-*/cert-* checks serve
        security duty too but are listed only under linters so
        tool-install consumers don't double-install them (the Swift
        PR #414 lesson).
        """
        assert LANGUAGE_CONFIGS["cpp"]["security_tools"] == [
            "gitleaks",
            "flawfinder",
            "osv-scanner",
        ]

    def test_cpp_supported_versions_exact(self) -> None:
        """Test cpp supported_versions is the compiler CI builds with.

        The generated CMakeLists.txt pins CMAKE_CXX_STANDARD to 17
        (utils.cpp.CPP_STANDARD), so a language standard is no CI input.
        """
        assert LANGUAGE_CONFIGS["cpp"]["supported_versions"] == ["gcc"]

    def test_cpp_package_manager_exact(self) -> None:
        """Test cpp package_manager is exactly cmake-conan."""
        assert LANGUAGE_CONFIGS["cpp"]["package_manager"] == "cmake-conan"

    # Config Keys Exact Tests
    def test_language_configs_has_exactly_10_languages(self) -> None:
        """Test LANGUAGE_CONFIGS has exactly 10 supported languages."""
        assert len(LANGUAGE_CONFIGS) == 10

    def test_language_configs_contains_python(self) -> None:
        """Test LANGUAGE_CONFIGS contains python key."""
        assert "python" in LANGUAGE_CONFIGS

    def test_language_configs_contains_typescript(self) -> None:
        """Test LANGUAGE_CONFIGS contains typescript key."""
        assert "typescript" in LANGUAGE_CONFIGS

    def test_language_configs_contains_go(self) -> None:
        """Test LANGUAGE_CONFIGS contains go key."""
        assert "go" in LANGUAGE_CONFIGS

    def test_language_configs_contains_rust(self) -> None:
        """Test LANGUAGE_CONFIGS contains rust key."""
        assert "rust" in LANGUAGE_CONFIGS

    def test_language_configs_contains_java(self) -> None:
        """Test LANGUAGE_CONFIGS contains java key."""
        assert "java" in LANGUAGE_CONFIGS

    def test_language_configs_contains_csharp(self) -> None:
        """Test LANGUAGE_CONFIGS contains csharp key."""
        assert "csharp" in LANGUAGE_CONFIGS

    def test_language_configs_contains_ruby(self) -> None:
        """Test LANGUAGE_CONFIGS contains ruby key."""
        assert "ruby" in LANGUAGE_CONFIGS

    def test_language_configs_contains_swift(self) -> None:
        """Test LANGUAGE_CONFIGS contains swift key."""
        assert "swift" in LANGUAGE_CONFIGS

    def test_language_configs_contains_kotlin(self) -> None:
        """Test LANGUAGE_CONFIGS contains kotlin key."""
        assert "kotlin" in LANGUAGE_CONFIGS

    def test_language_configs_contains_cpp(self) -> None:
        """Test LANGUAGE_CONFIGS contains cpp key."""
        assert "cpp" in LANGUAGE_CONFIGS

    def test_all_configs_have_test_framework_key(self) -> None:
        """Test all language configs have test_framework key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "test_framework" in config, f"{lang} missing test_framework"

    def test_all_configs_have_linters_key(self) -> None:
        """Test all language configs have linters key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "linters" in config, f"{lang} missing linters"

    def test_all_configs_have_formatters_key(self) -> None:
        """Test all language configs have formatters key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "formatters" in config, f"{lang} missing formatters"

    def test_all_configs_have_security_tools_key(self) -> None:
        """Test all language configs have security_tools key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "security_tools" in config, f"{lang} missing security_tools"

    def test_all_configs_have_supported_versions_key(self) -> None:
        """Test all language configs have supported_versions key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "supported_versions" in config, f"{lang} missing supported_versions"

    def test_all_configs_have_package_manager_key(self) -> None:
        """Test all language configs have package_manager key."""
        for lang, config in LANGUAGE_CONFIGS.items():
            assert "package_manager" in config, f"{lang} missing package_manager"

    def test_all_linters_are_non_empty_lists(self) -> None:
        """Test all linters are non-empty lists."""
        for lang, config in LANGUAGE_CONFIGS.items():
            linters = config["linters"]
            assert isinstance(linters, list), f"{lang} linters not a list"
            assert len(linters) > 0, f"{lang} linters is empty"

    def test_all_formatters_are_non_empty_lists(self) -> None:
        """Test all formatters are non-empty lists."""
        for lang, config in LANGUAGE_CONFIGS.items():
            formatters = config["formatters"]
            assert isinstance(formatters, list), f"{lang} formatters not a list"
            assert len(formatters) > 0, f"{lang} formatters is empty"

    def test_all_security_tools_are_non_empty_lists(self) -> None:
        """Test all security_tools are non-empty lists."""
        for lang, config in LANGUAGE_CONFIGS.items():
            security_tools = config["security_tools"]
            assert isinstance(security_tools, list), f"{lang} security_tools not a list"
            assert len(security_tools) > 0, f"{lang} security_tools is empty"

    def test_all_supported_versions_are_non_empty_lists(self) -> None:
        """Test all supported_versions are non-empty lists."""
        for lang, config in LANGUAGE_CONFIGS.items():
            versions = config["supported_versions"]
            assert isinstance(versions, list), f"{lang} versions not a list"
            assert len(versions) > 0, f"{lang} versions is empty"


class TestCIGeneratorTemplatePath:
    """Tests for the deterministic, no-API template path (Phase 1)."""

    @pytest.mark.parametrize(
        "language",
        ["python", "typescript", "go", "rust", "swift", "kotlin", "cpp", "java"],
    )
    def test_generate_from_template_for_supported_language(self, language: str) -> None:
        """Each canonical language renders without an orchestrator."""
        generator = CIGenerator(language=language)

        workflow = generator.generate_workflow_from_template(project_name="my-app")

        assert workflow.is_valid
        assert workflow.language == language
        assert workflow.content
        # Reference templates ship a 'quality' job; validation should pass.
        assert "quality" in workflow.content

    def test_generate_workflow_uses_template_when_no_orchestrator(self) -> None:
        """Calling generate_workflow() with no orchestrator picks the template path."""
        generator = CIGenerator(language="python", project_name="my-app")

        workflow = generator.generate_workflow()

        assert workflow.is_valid
        # Output should match what generate_workflow_from_template returns.
        from_template = generator.generate_workflow_from_template(project_name="my-app")
        assert workflow.content == from_template.content

    def test_generate_workflow_falls_back_to_ai_when_orchestrator_provided(
        self,
    ) -> None:
        """When an orchestrator is supplied the legacy AI path is taken."""
        # Build a minimal valid workflow YAML for the AI mock to return.
        valid_yaml = (
            "name: Test\n"
            "on: [push]\n"
            "jobs:\n"
            "  quality:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo hi\n"
        )
        mock_orchestrator = Mock(spec=AIOrchestrator)
        mock_orchestrator.generate.return_value = GenerationResult(
            content=valid_yaml,
            format="yaml",
            token_usage=TokenUsage(input_tokens=10, output_tokens=20),
            model=ModelConfig.SONNET,
            message_id="msg_test",
        )

        generator = CIGenerator(mock_orchestrator, "python")
        workflow = generator.generate_workflow()

        assert workflow.is_valid
        mock_orchestrator.generate.assert_called_once()

    def test_generate_from_template_raises_for_missing_template(
        self, tmp_path: Path
    ) -> None:
        """Missing reference template raises FileNotFoundError."""
        # Point reference_dir at an empty directory.
        generator = CIGenerator(
            language="python",
            reference_dir=tmp_path,
        )

        with pytest.raises(FileNotFoundError, match="reference CI template"):
            generator.generate_workflow_from_template()

    def test_project_name_substituted_into_template(self, tmp_path: Path) -> None:
        """A ``<<% project_name %>>`` placeholder renders with the real value."""
        # Build a synthetic reference template that *does* use the
        # placeholder. The real reference YAMLs do not yet (intentional —
        # the API is forward-looking); this fixture proves the wiring
        # works the moment a maintainer adds it.
        reference_dir = tmp_path / "ref"
        reference_dir.mkdir()
        (reference_dir / "python.yml").write_text(
            "name: CI for <<% project_name %>>\n"
            "on: [push]\n"
            "jobs:\n"
            "  quality:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo <<% project_name %>>\n",
            encoding="utf-8",
        )

        generator = CIGenerator(
            language="python",
            reference_dir=reference_dir,
            project_name="my-cool-app",
        )
        workflow = generator.generate_workflow()

        assert workflow.is_valid
        assert "name: CI for my-cool-app" in workflow.content
        assert "echo my-cool-app" in workflow.content
        # The placeholder must be fully substituted.
        assert "<<% project_name %>>" not in workflow.content

    def test_project_name_none_renders_empty_string(self, tmp_path: Path) -> None:
        """``project_name=None`` coerces to ``""`` rather than the string "None"."""
        reference_dir = tmp_path / "ref"
        reference_dir.mkdir()
        (reference_dir / "python.yml").write_text(
            "name: CI<<% project_name %>>\n"
            "on: [push]\n"
            "jobs:\n"
            "  quality:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo hi\n",
            encoding="utf-8",
        )

        generator = CIGenerator(
            language="python",
            reference_dir=reference_dir,
        )
        workflow = generator.generate_workflow_from_template()

        assert workflow.is_valid
        # ``None`` would have produced "name: CINone" — that's the bug
        # the StrictUndefined+coercion change fixed.
        assert "None" not in workflow.content
        assert "name: CI\n" in workflow.content

    def test_python_workflow_imports_the_app_it_built(self) -> None:
        """The build job checks the app's wheel, from outside the checkout."""
        generator = CIGenerator(language="python", project_name="my-cool-app")

        jobs = yaml.safe_load(generator.generate_workflow().content)["jobs"]

        (verify,) = (
            step for step in jobs["build"]["steps"] if "import" in step.get("run", "")
        )
        assert verify["run"].splitlines() == [
            'cd "$RUNNER_TEMP"',
            'python -c "import my_cool_app; print(my_cool_app.__version__)"',
        ]

    def test_python_quality_job_runs_the_scripts_and_nothing_else(self) -> None:
        """Checks live in the scripts, so CI and a person can't disagree."""
        generator = CIGenerator(language="python", project_name="my-cool-app")

        jobs = yaml.safe_load(generator.generate_workflow().content)["jobs"]

        commands = [step["run"] for step in jobs["quality"]["steps"] if "run" in step]
        assert commands[1:] == ["./scripts/check-all.sh", "./scripts/mutation.sh"]
        assert commands[0].splitlines() == [
            "python -m pip install --upgrade pip",
            "python -m pip install -r requirements.txt -r requirements-dev.txt",
        ]

    def test_python_workflow_needs_nothing_from_sgsg(self) -> None:
        """No step imports sgsg, or uploads with a token nobody has."""
        generator = CIGenerator(language="python", project_name="my-cool-app")

        content = generator.generate_workflow().content.lower()

        assert "start_green_stay_green" not in content
        assert "codecov" not in content
        assert "secrets." not in content

    def test_python_workflow_needs_a_project_name(self) -> None:
        """Without a name it raises, rather than aiming Bandit at ``/``."""
        generator = CIGenerator(language="python")

        with pytest.raises(UndefinedError, match="package_name"):
            generator.generate_workflow()

    def test_undeclared_placeholder_raises_strict_undefined(
        self, tmp_path: Path
    ) -> None:
        """Adding a new placeholder without wiring it raises at render time."""
        reference_dir = tmp_path / "ref"
        reference_dir.mkdir()
        (reference_dir / "python.yml").write_text(
            "name: CI <<% missing_var %>>\n"
            "jobs:\n  quality:\n    runs-on: ubuntu-latest\n"
            "    steps:\n      - run: echo hi\n",
            encoding="utf-8",
        )

        generator = CIGenerator(language="python", reference_dir=reference_dir)
        with pytest.raises(UndefinedError):
            generator.generate_workflow_from_template()


class TestCompiledLanguageReferenceTemplates:
    """The Go, Rust and Swift workflows run the project's own scripts.

    A check that CI spelled out for itself could disagree with the one a
    developer runs, so CI has no commands of its own beyond installing tools.
    """

    LANGUAGES = ("go", "rust", "swift")

    @staticmethod
    def _parse(language: str) -> dict[Any, Any]:
        """Render and parse the workflow for ``language``."""
        content = CIGenerator(language=language).generate_workflow_from_template()
        parsed = yaml.safe_load(content.content)
        assert isinstance(parsed, dict)
        return parsed

    @staticmethod
    def _uses(parsed: dict[Any, Any]) -> list[str]:
        """List every action the workflow uses."""
        return [
            step["uses"]
            for job in parsed["jobs"].values()
            for step in job["steps"]
            if "uses" in step
        ]

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_quality_job_ends_with_check_all(self, language: str) -> None:
        """The last step of the quality job is the local gate itself."""
        steps = self._parse(language)["jobs"]["quality"]["steps"]
        assert steps[-1]["run"] == "./scripts/check-all.sh"

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_pre_commit_job_runs_every_hook(self, language: str) -> None:
        """CI runs the same hooks as a commit does, over all files."""
        steps = self._parse(language)["jobs"]["pre-commit"]["steps"]
        assert steps[-1]["run"].startswith("pre-commit run --all-files")

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_push_jobs_stay_within_15_minutes(self, language: str) -> None:
        """Jobs that run on a push stop after 15 minutes."""
        jobs = self._parse(language)["jobs"]
        assert jobs["quality"]["timeout-minutes"] <= 15
        assert jobs["pre-commit"]["timeout-minutes"] <= 15

    @pytest.mark.parametrize("language", ["go", "rust"])
    def test_mutation_testing_stays_off_the_push_path(self, language: str) -> None:
        """Mutation testing runs on a schedule or by hand, never on a push."""
        parsed = self._parse(language)
        assert parsed["jobs"]["mutation"]["if"] == (
            "github.event_name == 'schedule' ||"
            " github.event_name == 'workflow_dispatch'"
        )
        # PyYAML reads the bare key `on` as True.
        assert "schedule" in parsed[True]

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_token_can_only_read(self, language: str) -> None:
        """The workflow never needs to write to the repository."""
        assert self._parse(language)["permissions"] == {"contents": "read"}

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_no_action_needs_a_secret(self, language: str) -> None:
        """A fresh repository has no Codecov token, so nothing asks for one."""
        parsed = self._parse(language)
        assert not [action for action in self._uses(parsed) if "codecov" in action]
        assert "secrets." not in yaml.safe_dump(parsed)

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_checkout_runs_on_a_supported_node(self, language: str) -> None:
        """GitHub removed Node 20, which checkout v4 needs."""
        checkouts = {
            action
            for action in self._uses(self._parse(language))
            if action.startswith("actions/checkout@")
        }
        assert checkouts == {"actions/checkout@v7"}

    def test_go_version_comes_from_go_mod(self) -> None:
        """No Go release is written into the workflow."""
        setups = [
            step["with"]
            for job in self._parse("go")["jobs"].values()
            for step in job["steps"]
            if step.get("uses", "").startswith("actions/setup-go@")
        ]
        assert len(setups) == 3
        for options in setups:
            assert options["go-version-file"] == "go.mod"
            assert "go-version" not in options

    def test_rust_jobs_install_the_pinned_toolchain(self) -> None:
        """Every Rust job installs what rust-toolchain.toml names."""
        for job in self._parse("rust")["jobs"].values():
            runs = [step.get("run") for step in job["steps"]]
            assert "rustup toolchain install" in runs

    def test_rust_tools_match_the_versions_the_scripts_name(self) -> None:
        """CI installs the releases that the scripts tell a developer to."""
        installed = {
            step["with"]["tool"]
            for job in self._parse("rust")["jobs"].values()
            for step in job["steps"]
            if step.get("uses", "").startswith("taiki-e/install-action@")
        }
        assert installed == {
            ",".join(
                (
                    f"cargo-llvm-cov@{CARGO_LLVM_COV_VERSION}",
                    f"cargo-audit@{CARGO_AUDIT_VERSION}",
                )
            ),
            f"cargo-mutants@{CARGO_MUTANTS_VERSION}",
        }

    def test_swift_jobs_run_on_macos(self) -> None:
        """SwiftUI ships only in Apple's SDKs."""
        for name, job in self._parse("swift")["jobs"].items():
            assert job["runs-on"] == "macos-latest", f"{name} must run on macOS"


def _all_run_commands(parsed_workflow: dict[str, Any]) -> list[str]:
    """Collect every step ``run`` command across all workflow jobs.

    Parsing (instead of scanning raw content) lets assertions target the
    commands that actually execute while YAML comments stay free to
    document decisions honestly — the PR #414 review noted raw string
    assertions are brittle exactly because they cannot tell the two
    apart.

    Args:
        parsed_workflow: ``yaml.safe_load`` result for a workflow.

    Returns:
        Every non-empty ``run`` value, in job/step order.
    """
    return [
        step["run"]
        for job in parsed_workflow["jobs"].values()
        for step in job["steps"]
        if step.get("run")
    ]


class TestRubyReferenceTemplate:
    """Tests for the Ruby reference CI workflow (#373/#374).

    The ruby scaffold is a plain-Ruby (non-Rails, non-gem) project
    whose quality policy lives in two single homes: .rubocop.yml
    (format/lint/complexity/security cops) and spec/spec_helper.rb
    (the SimpleCov >=90% line-coverage bound). Every assertion here
    checks that the workflow runs thin bundle invocations against that
    policy and restates none of it — the same manifest-owned shape the
    Kotlin/Java/C# workflows follow.
    """

    @pytest.fixture
    def ruby_workflow(self) -> CIWorkflow:
        """Render the deterministic Ruby reference workflow."""
        return CIGenerator(language="ruby").generate_workflow_from_template()

    def test_workflow_is_valid_yaml(self, ruby_workflow: CIWorkflow) -> None:
        """Rendered workflow parses with yaml.safe_load and validates."""
        parsed = yaml.safe_load(ruby_workflow.content)
        assert ruby_workflow.is_valid
        assert isinstance(parsed, dict)
        assert parsed["name"] == "Ruby Quality Checks"

    def test_workflow_has_only_the_quality_job(self, ruby_workflow: CIWorkflow) -> None:
        """Workflow declares exactly the quality job — no packaging.

        The generated scaffold is a plain-Ruby project without a
        .gemspec, so a `gem build` job would be red on every push;
        packaging arrives together with the gemspec.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        assert set(parsed["jobs"]) == {"quality"}

    def test_quality_job_runs_on_ubuntu(self, ruby_workflow: CIWorkflow) -> None:
        """The quality job runs on ubuntu: MRI Ruby needs no macOS."""
        parsed = yaml.safe_load(ruby_workflow.content)
        assert parsed["jobs"]["quality"]["runs-on"] == "ubuntu-latest"

    def test_ruby_matrix_runs_only_maintained_lines(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """The quality job matrixes over exactly the 3.3/3.4 lines.

        These are the Ruby lines still receiving upstream maintenance
        (3.1/3.2 reached EOL; verified against ruby-lang.org's branch
        table, 2026-06); the matrix bumps together with
        LANGUAGE_CONFIGS["ruby"]["supported_versions"] and the
        generated .rubocop.yml's TargetRubyVersion.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        matrix = parsed["jobs"]["quality"]["strategy"]["matrix"]
        assert matrix["ruby-version"] == ["3.3", "3.4"]

    def test_setup_actions_are_pinned_to_majors(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """checkout and setup-ruby are pinned to major versions."""
        content = ruby_workflow.content
        assert "actions/checkout@v4" in content
        assert "ruby/setup-ruby@v1" in content

    def test_setup_ruby_installs_gems_via_bundler_cache(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """setup-ruby's bundler-cache owns the install — no extra step.

        bundler-cache: true runs `bundle install` and caches the gems
        inside the action, so a separate (and cache-blind) install run
        command would only duplicate it.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        setup_steps = [
            step
            for step in parsed["jobs"]["quality"]["steps"]
            if "ruby/setup-ruby" in step.get("uses", "")
        ]
        assert len(setup_steps) == 1
        assert setup_steps[0]["with"]["bundler-cache"] is True
        run_commands = _all_run_commands(parsed)
        assert not any("bundle install" in cmd for cmd in run_commands)

    def test_rubocop_run_defers_the_policy_to_rubocop_yml(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """CI runs RuboCop's full cop set against .rubocop.yml only.

        Format (Layout), lint (Lint/Style), the
        Metrics/CyclomaticComplexity <=10 ceiling, and the Security
        department all live in .rubocop.yml — the same file the
        pre-commit hook and scripts/lint.sh read — so the invocation
        carries no --only/--except selection and no restated bound.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        run_commands = _all_run_commands(parsed)
        rubocop_runs = [c for c in run_commands if "rubocop" in c]
        assert rubocop_runs == ["bundle exec rubocop --force-exclusion"]

    def test_security_gate_is_bundler_audit_not_brakeman(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """Dependency CVEs gate via an updated bundler-audit run.

        The advisory-db update precedes the check (CI runners have
        network access, so a stale-db pass is not acceptable there).
        Brakeman is deliberately absent: it is Rails-specific and
        errors on plain-Ruby projects — parity with the generated
        Gemfile, which does not pin it.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        run_commands = _all_run_commands(parsed)
        audit_runs = [c for c in run_commands if "bundler-audit" in c]
        assert len(audit_runs) == 1
        assert "bundler-audit update" in audit_runs[0]
        assert "bundler-audit check" in audit_runs[0]
        assert audit_runs[0].index("update") < audit_runs[0].index("check")
        assert not any("brakeman" in c for c in run_commands)

    def test_coverage_step_defers_the_bound_to_spec_helper(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """No run command restates the SimpleCov coverage threshold.

        The >=90% bound lives in spec/spec_helper.rb (its single
        home); COVERAGE=true activates the gate without duplicating
        the number, and SimpleCov fails the rspec run directly when
        the bound is missed — so the suite executes exactly once.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        run_commands = _all_run_commands(parsed)
        rspec_runs = [c for c in run_commands if "rspec" in c]
        assert len(rspec_runs) == 1
        assert rspec_runs[0].startswith("COVERAGE=true bundle exec rspec")
        assert not any("90" in cmd for cmd in run_commands)
        assert not any("minimum" in cmd.lower() for cmd in run_commands)

    def test_codecov_upload_cannot_fail_ci(self, ruby_workflow: CIWorkflow) -> None:
        """The tokenless Codecov upload is best-effort, never a gate.

        A fresh project has no CODECOV_TOKEN secret, so a failing
        upload must not start the project red; the enforced coverage
        gate is the spec_helper-backed SimpleCov run in the rspec
        step.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        codecov_steps = [
            step
            for job in parsed["jobs"].values()
            for step in job["steps"]
            if "codecov" in step.get("uses", "")
        ]
        assert len(codecov_steps) == 1
        assert codecov_steps[0]["uses"] == "codecov/codecov-action@v6"
        assert codecov_steps[0]["with"]["fail_ci_if_error"] is False

    def test_workflow_writes_nothing_to_github_env(
        self, ruby_workflow: CIWorkflow
    ) -> None:
        """Nothing discovered at runtime is exported to GITHUB_ENV.

        The Swift PR #414 review flagged unvalidated GITHUB_ENV writes
        as the documented Actions env-injection vector; like the
        Kotlin, cpp, java, and csharp workflows, every value here is a
        static literal, so there is no dynamic discovery and no
        GITHUB_ENV/GITHUB_PATH write to guard.
        """
        parsed = yaml.safe_load(ruby_workflow.content)
        run_commands = _all_run_commands(parsed)
        assert not any("GITHUB_ENV" in cmd for cmd in run_commands)
        assert not any("GITHUB_PATH" in cmd for cmd in run_commands)
