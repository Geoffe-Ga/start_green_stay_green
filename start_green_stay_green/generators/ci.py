"""CI pipeline generator for target projects.

Generates GitHub Actions workflows customized to target project language
and framework.

Default path: render the deterministic, version-controlled YAML templates
in ``reference/ci/<language>.yml`` through Jinja2, substituting the
project name. The optional Claude-powered path is reserved for the
``green enhance`` flow (Phase 3 of the optimization roadmap) and only
runs when an :class:`AIOrchestrator` is provided.
"""

from __future__ import annotations

from dataclasses import dataclass
import io
from typing import Any
from typing import TYPE_CHECKING

from jinja2 import Environment
from jinja2 import StrictUndefined
import yaml

from start_green_stay_green.ai.prompts.manager import get_default_manager
from start_green_stay_green.generators.base import BaseGenerator
from start_green_stay_green.generators.ci_windows import append_windows_job
from start_green_stay_green.utils.assets import ASSET_ROOT
from start_green_stay_green.utils.yaml_utils import strip_markdown_fences

if TYPE_CHECKING:
    from pathlib import Path

    from start_green_stay_green.ai.orchestrator import AIOrchestrator
    from start_green_stay_green.ai.orchestrator import GenerationResult


# Reference CI templates ship with the package. Each ``<language>.yml`` is
# a deterministic baseline that ``green init`` renders without calling
# Claude. The directory is resolved relative to the package rather than
# CWD (see ``utils.assets``) so the generator works whether installed or
# run in-tree.
REFERENCE_CI_DIR = ASSET_ROOT / "reference" / "ci"

# The pre-commit release every generated workflow installs. The Python
# manifest pins the same one (a test compares the two).
PRE_COMMIT_VERSION = "4.7.0"

# Supported languages and their configurations
LANGUAGE_CONFIGS: dict[str, dict[str, Any]] = {
    "python": {
        "test_framework": "pytest",
        "linters": ["ruff", "pylint", "vulture", "mypy"],
        "formatters": ["black", "isort"],
        "security_tools": ["bandit", "pip-audit"],
        "supported_versions": ["3.11", "3.12", "3.13"],
        "package_manager": "pip",
    },
    "typescript": {
        "test_framework": "jest",
        "linters": ["eslint", "tsc"],
        "formatters": ["prettier", "eslint"],
        "security_tools": ["npm_audit"],
        "supported_versions": ["22", "24"],
        "package_manager": "npm",
    },
    "go": {
        "test_framework": "go_test",
        "linters": ["golangci-lint"],
        "formatters": ["gofmt", "goimports"],
        # golangci-lint also runs gosec (.golangci.yml).
        "security_tools": ["govulncheck"],
        # The two releases Go still patches. go.mod names the one in use.
        "supported_versions": ["1.26", "1.27"],
        "package_manager": "go_modules",
    },
    "rust": {
        "test_framework": "cargo_test",
        "linters": ["clippy"],
        "formatters": ["rustfmt"],
        "security_tools": ["cargo_audit"],
        # Rust patches only the newest stable; rust-toolchain.toml pins it.
        "supported_versions": ["1.101"],
        "package_manager": "cargo",
    },
    "swift": {
        # XCTest via `swift test`; Swift 6 toolchains also run any
        # swift-testing suites through the same command.
        "test_framework": "xctest",
        "linters": ["swiftlint"],
        "formatters": ["swift-format"],
        # SwiftLint's crash-safety/randomness rules also serve security
        # duty, but it is listed once (under linters) so tool-install
        # consumers don't double-install it. gitleaks covers secret
        # scanning (shared with pre-commit) and Periphery covers
        # dead-code analysis (scripts/security.sh).
        "security_tools": ["gitleaks", "osv-scanner", "periphery"],
        # The Swift releases in Xcode 26 and 27. Older toolchains cannot
        # build against the SDKs on GitHub's runners.
        "supported_versions": ["6.3", "6.4"],
        "package_manager": "spm",
    },
    "kotlin": {
        # JUnit on the plain JVM via Gradle; coverage is measured and
        # gated by Kover (koverVerifyDebug), whose >=90% bound lives in
        # the generated app/build.gradle.kts — the single source of
        # truth, deliberately not duplicated in the workflow.
        "test_framework": "junit",
        # ktlint genuinely is both a linter and a formatter (like ruff,
        # eslint, and rubocop), so it appears in both lists. detekt's
        # potential-bugs rules serve security duty too, but it is listed
        # once (here) so tool-install consumers don't double-install it.
        "linters": ["ktlint", "detekt"],
        "formatters": ["ktlint"],
        # gitleaks covers secret scanning (shared with pre-commit) and
        # osv-scanner covers dependency CVE scanning (scripts/security.sh).
        "security_tools": ["gitleaks", "osv-scanner"],
        # The JDK that runs Gradle, AGP and detekt; bytecode always
        # targets 17 (compileOptions in app/build.gradle.kts).
        "supported_versions": ["21"],
        "package_manager": "gradle",
    },
    "cpp": {
        # Catch2, not GoogleTest (the epic text named gtest): the #361
        # foundation chose Catch2 — conanfile.txt pins catch2/3.x and
        # the scaffolded tests use Catch2 macros — so CI stays
        # consistent with what the generated project actually builds.
        "test_framework": "catch2",
        "linters": ["clang-tidy", "cppcheck"],
        "formatters": ["clang-format"],
        # cppcheck and clang-tidy's clang-analyzer-*/cert-* checks serve
        # security duty too, but each is listed once (under linters) so
        # tool-install consumers don't double-install them. gitleaks
        # covers secret scanning (shared with pre-commit), flawfinder the
        # CWE-mapped dangerous-API scan and osv-scanner dependency CVEs
        # (scripts/security.sh).
        "security_tools": ["gitleaks", "flawfinder", "osv-scanner"],
        # The compiler CI builds with, not a language standard: the
        # generated CMakeLists.txt pins C++17 (utils.cpp.CPP_STANDARD).
        # The scripts also work with Clang, but a second compiler in CI
        # could fail where the local check passed.
        "supported_versions": ["gcc"],
        # CMake drives the build; Conan 2 provisions Catch2 and the
        # CMake toolchain file. The Tizen native SDK comes from Tizen
        # Studio, not from the package manager (see reference/ci/cpp.yml
        # for the .tpk packaging stance).
        "package_manager": "cmake-conan",
    },
    "java": {
        "test_framework": "junit",
        "linters": ["checkstyle"],
        "formatters": ["google-java-format"],
        "security_tools": ["spotbugs", "osv-scanner"],
        "supported_versions": ["21", "25"],
        "package_manager": "maven",
    },
    "csharp": {
        "test_framework": "xunit",
        "linters": ["roslyn"],
        "formatters": ["dotnet_format"],
        "security_tools": ["security_code_scan"],
        "supported_versions": ["10.0"],
        "package_manager": "nuget",
    },
    "ruby": {
        "test_framework": "rspec",
        "linters": ["rubocop"],
        "formatters": ["rubocop"],
        # bundler-audit owns dependency CVE scanning (#373); Brakeman is
        # Rails-specific and errors on the plain-Ruby scaffold, so it is
        # documented (scripts/security.sh) rather than wired.
        "security_tools": ["bundler-audit"],
        # The Ruby lines still receiving upstream maintenance (3.1/3.2
        # reached EOL; verified against ruby-lang.org's branch table).
        # Bump together with reference/ci/ruby.yml's matrix and the
        # generated .rubocop.yml TargetRubyVersion.
        "supported_versions": ["3.3", "3.4", "4.0"],
        "package_manager": "bundler",
    },
}


@dataclass(frozen=True)
class CIWorkflow:
    """GitHub Actions workflow configuration.

    Attributes:
        name: Workflow name.
        content: Complete YAML workflow content.
        language: Target programming language.
        is_valid: Whether the workflow YAML is valid.
        error_message: Any validation error message.
    """

    name: str
    content: str
    language: str
    is_valid: bool
    error_message: str | None = None


class CIGenerator(BaseGenerator):
    """Generates customized CI/CD pipelines for target projects.

    Supports multiple programming languages and frameworks. Generates comprehensive
    GitHub Actions workflows including multi-version testing, linting, security
    scanning, coverage analysis, and mutation testing.

    Attributes:
        orchestrator: AI orchestrator for generation tasks.
        language: Target programming language.
        framework: Optional target framework (e.g., FastAPI, Django, Spring).
        test_framework: Testing framework for the language.
        supported_versions: List of language versions to test against.
    """

    def __init__(
        self,
        orchestrator: AIOrchestrator | None = None,
        language: str = "python",
        *,
        framework: str | None = None,
        reference_dir: Path | None = None,
        project_name: str | None = None,
    ) -> None:
        """Initialize CI Generator.

        Args:
            orchestrator: Optional AIOrchestrator for the legacy
                Claude-generated path. Default :data:`None` selects the
                deterministic template-based path
                (``generate_workflow_from_template``).
            language: Target language (python, typescript, go, rust, swift,
                kotlin, java, csharp, ruby).
            framework: Optional framework (e.g., FastAPI, Express, Gin).
            reference_dir: Directory containing ``<language>.yml``
                reference templates. Defaults to ``reference/ci/`` shipped
                with the package.
            project_name: Optional project name forwarded to
                :meth:`generate_workflow_from_template` so any
                ``<<% project_name %>>`` placeholder in the reference
                template renders with the real value. ``None`` is
                coerced to ``""`` at render time.

        Raises:
            ValueError: If language is not supported.
        """
        self.orchestrator = orchestrator

        language = language.lower()
        if language not in LANGUAGE_CONFIGS:
            supported = ", ".join(LANGUAGE_CONFIGS.keys())
            msg = f"Unsupported language: {language}. Supported: {supported}"
            raise ValueError(msg)

        self.language = language
        self.framework = framework
        self.project_name = project_name
        config = LANGUAGE_CONFIGS[language]
        self.test_framework = config["test_framework"]
        self.supported_versions = config["supported_versions"]
        self.reference_dir = reference_dir or REFERENCE_CI_DIR

    def generate_workflow(
        self, *, windows_ci: bool = False, scripts_dir: str = "scripts"
    ) -> CIWorkflow:
        """Generate a customized CI workflow.

        By default this renders the deterministic ``reference/ci/<language>.yml``
        baseline through Jinja2 (no API call). If an
        :class:`AIOrchestrator` was passed at construction time the legacy
        Claude-generated path is used instead, preserving backward
        compatibility for callers that rely on AI tuning.

        Args:
            windows_ci: Opt-in flag (#388): append a ``quality-windows``
                job that runs the generated project's quality gates on
                ``windows-latest`` through Git Bash. Default ``False``
                leaves the generated workflow byte-for-byte unchanged.
            scripts_dir: Folder holding this language's gate scripts,
                relative to the project root. Multi-language projects keep
                them in ``scripts/<language>``.

        Returns:
            CIWorkflow with generated YAML content and validation status.

        Raises:
            GenerationError: If AI generation fails (orchestrator path).
            ValueError: If validation fails, the template is missing, or
                ``windows_ci`` is requested for a language without a
                supported Windows leg (see
                :data:`~.ci_windows.WINDOWS_CI_LANGUAGES`).
        """
        if self.orchestrator is None:
            return self.generate_workflow_from_template(
                project_name=self.project_name,
                windows_ci=windows_ci,
                scripts_dir=scripts_dir,
            )

        # Build context for AI generation
        language_config = LANGUAGE_CONFIGS[self.language]
        context = self._build_generation_context(language_config)

        # Generate workflow using AI
        result = self._generate_with_ai(context)

        # Validate generated workflow
        return self._maybe_append_windows_leg(
            self._validate_and_parse(result.content),
            windows_ci=windows_ci,
        )

    def generate_workflow_from_template(
        self,
        *,
        project_name: str | None = None,
        windows_ci: bool = False,
        scripts_dir: str = "scripts",
    ) -> CIWorkflow:
        """Render the deterministic CI template for the configured language.

        Reads ``reference/ci/<language>.yml`` and runs it through Jinja2 so
        callers can substitute the project name (or any future
        placeholders). The reference templates are valid YAML even before
        rendering — Jinja syntax uses the custom delimiters
        ``<<% project_name %>>`` (see the ``Environment`` configuration
        below) so existing GitHub Actions ``${{ … }}`` expressions in
        the templates pass through verbatim. Files without placeholders
        are returned essentially unchanged.

        Args:
            project_name: Optional project name to substitute into any
                ``<<% project_name %>>`` placeholders. ``None`` is
                coerced to ``""`` so the literal string ``"None"`` is
                never baked into the rendered YAML.
            windows_ci: Opt-in flag (#388): append the
                ``quality-windows`` job after rendering. Default
                ``False`` leaves the rendered workflow byte-for-byte
                unchanged.
            scripts_dir: Folder holding the gate scripts, as in
                :meth:`generate_workflow`.

        Returns:
            ``CIWorkflow`` with the rendered, validated YAML.

        Raises:
            FileNotFoundError: If no reference template exists for the
                language.
            jinja2.UndefinedError: If a template references a
                placeholder that has not been wired through this
                method's ``render(...)`` kwargs (raised eagerly thanks
                to ``StrictUndefined``).
            ValueError: If the rendered YAML fails structural
                validation, or ``windows_ci`` is requested for a
                language without a supported Windows leg.
        """
        template_path = self.reference_dir / f"{self.language}.yml"
        if not template_path.exists():
            msg = (
                f"No reference CI template for language '{self.language}': "
                f"expected {template_path}"
            )
            raise FileNotFoundError(msg)

        return self._maybe_append_windows_leg(
            self._validate_and_parse(
                self._render(template_path, project_name, scripts_dir)
            ),
            windows_ci=windows_ci,
        )

    def generate_mutation_workflow(self, *, scripts_dir: str = "scripts") -> str | None:
        """Render the scheduled mutation-test workflow, where there is one.

        Languages with a ``reference/ci/<language>-mutation.yml`` run
        mutation tests weekly and by hand, outside the workflow that every
        push waits for.

        Args:
            scripts_dir: Folder holding the gate scripts, as in
                :meth:`generate_workflow`.

        Returns:
            The workflow YAML, or ``None`` if the language has no such file.
        """
        template_path = self.reference_dir / f"{self.language}-mutation.yml"
        if not template_path.exists():
            return None
        return self._render(template_path, self.project_name, scripts_dir)

    def _render(
        self, template_path: Path, project_name: str | None, scripts_dir: str
    ) -> str:
        """Fill the placeholders of one reference workflow.

        Args:
            template_path: The reference YAML to render.
            project_name: The app's name, or ``None`` when there is none.
            scripts_dir: Folder holding the gate scripts.

        Returns:
            The rendered YAML text.
        """
        raw = template_path.read_text(encoding="utf-8")

        # The reference YAMLs already contain GitHub Actions ``${{ }}``
        # expressions, which collide with Jinja2's default delimiters.
        # Use custom delimiters (``<<%`` / ``%>>``) so existing templates
        # render unchanged unless a maintainer opts in to a placeholder.
        # autoescape stays off because the rendered output is YAML, not
        # HTML — the Jinja XSS warning does not apply.
        env = Environment(  # nosec B701 — YAML output, no HTML/XSS surface
            variable_start_string="<<%",
            variable_end_string="%>>",
            block_start_string="<%",
            block_end_string="%>",
            comment_start_string="<#",
            comment_end_string="#>",
            autoescape=False,  # noqa: S701 — YAML output
            keep_trailing_newline=True,
            undefined=StrictUndefined,
        )
        # Coerce ``project_name=None`` to "" so a template that references
        # the placeholder does not get the literal string "None" silently
        # baked into the output. ``StrictUndefined`` makes any *other*
        # placeholder added later but not passed here raise loudly at
        # render time instead of silently emitting the empty string.
        text = env.from_string(raw).render(
            project_name=project_name or "",
            language=self.language,
            pre_commit_version=PRE_COMMIT_VERSION,
        )
        return text.replace("./scripts/", f"./{scripts_dir}/")

    def _maybe_append_windows_leg(
        self,
        workflow: CIWorkflow,
        *,
        windows_ci: bool,
    ) -> CIWorkflow:
        """Append the opt-in Windows leg when ``windows_ci`` is set (#388).

        Default off: when the flag is unset the workflow is returned
        untouched, keeping the generated CI byte-for-byte identical to
        the pre-flag output. When set, the ``quality-windows`` job is
        appended under the workflow's ``jobs`` mapping and the combined
        document is re-validated.

        Args:
            workflow: The validated baseline workflow.
            windows_ci: ``True`` to append the Windows leg.

        Returns:
            The workflow, extended with the Windows leg when opted in.

        Raises:
            ValueError: If the language has no supported Windows leg,
                the leg cannot attach under ``jobs``, or the combined
                workflow fails validation.
        """
        if not windows_ci:
            return workflow
        content = append_windows_job(workflow.content, self.language)
        return self._validate_and_parse(content)

    def _build_generation_context(
        self,
        language_config: dict[str, Any],
    ) -> str:
        """Build context for AI generation.

        Args:
            language_config: Language-specific configuration.

        Returns:
            Formatted context string for prompt injection.
        """
        versions = ", ".join(language_config["supported_versions"])
        framework_info = f"Framework: {self.framework}" if self.framework else ""

        return f"""
Language: {self.language.upper()}
{framework_info}
Test Framework: {language_config['test_framework']}
Linters: {', '.join(language_config['linters'])}
Security Tools: {', '.join(language_config['security_tools'])}
Supported Versions: {versions}
Package Manager: {language_config['package_manager']}

Quality Standards:
- Code Coverage: ≥90% minimum
- Branch Coverage: ≥85% minimum
- Mutation Score: ≥80% minimum (on main branch)
- Docstring/Comment Coverage: ≥95%
- No critical/high security vulnerabilities
- All linters must pass
- All tests must pass
- Type checking must pass (if applicable)

The CI workflow MUST:
1. Run linting and formatting checks
2. Run type checking (if applicable)
3. Run tests with coverage measurement
4. Run security scans
5. Support matrix testing for multiple language versions
6. Cache dependencies to speed up runs
7. Upload coverage reports
8. Run mutation testing on main branch only
9. Have clear job names and step descriptions
10. Use appropriate GitHub Actions
"""

    def _generate_with_ai(self, context: str) -> GenerationResult:
        """Generate workflow using AI orchestrator.

        The prompt body lives in
        ``ai/prompts/templates/ci_enhance.jinja2``; this method
        supplies the context dict and forwards to
        ``orchestrator.generate``.

        Args:
            context: Context information for generation.

        Returns:
            GenerationResult with workflow YAML content.

        Raises:
            GenerationError: If generation fails.
            ValueError: If orchestrator is None.
        """
        if self.orchestrator is None:
            msg = "AI orchestrator required for generate_with_ai()"
            raise ValueError(msg)

        prompt = get_default_manager().render(
            "ci_enhance",
            {"language": self.language, "context": context},
        )

        return self.orchestrator.generate(
            prompt=prompt,
            output_format="yaml",
        )

    def _validate_structure(self, parsed: dict[str, Any]) -> None:
        """Validate basic workflow structure.

        Args:
            parsed: Parsed YAML content as dictionary.

        Raises:
            TypeError: If parsed content is not a dictionary.
        """
        if not isinstance(parsed, dict):
            msg = "Generated workflow must be a YAML dictionary"
            raise TypeError(msg)

    def _validate_name_field(self, parsed: dict[str, Any]) -> None:
        """Validate workflow has name field.

        Args:
            parsed: Parsed YAML content.

        Raises:
            ValueError: If 'name' field is missing.
        """
        if "name" not in parsed:
            msg = "Workflow must have a 'name' field"
            raise ValueError(msg)

    def _validate_jobs_field(self, parsed: dict[str, Any]) -> None:
        """Validate workflow has jobs field.

        Args:
            parsed: Parsed YAML content.

        Raises:
            ValueError: If 'jobs' field is missing.
        """
        if "jobs" not in parsed:
            msg = "Workflow must have 'jobs' field"
            raise ValueError(msg)

    def _validate_jobs_type(self, parsed: dict[str, Any]) -> None:
        """Validate jobs field is a dictionary.

        Args:
            parsed: Parsed YAML content.

        Raises:
            TypeError: If jobs field is not a dictionary.
        """
        if not isinstance(parsed["jobs"], dict):
            msg = "Jobs must be a dictionary"
            raise TypeError(msg)

    def _validate_required_jobs(self, parsed: dict[str, Any]) -> None:
        """Validate required jobs are present.

        Args:
            parsed: Parsed YAML content.

        Raises:
            ValueError: If required jobs are missing.

        Note:
            Only requires 'quality' job. The 'test' job is optional as tests
            can be run within the quality job (as in reference/ci/python.yml).
            This matches the pattern used in reference CI workflows.
        """
        required_jobs = {"quality"}
        actual_jobs = set(parsed["jobs"].keys())
        missing_jobs = required_jobs - actual_jobs
        if missing_jobs:
            msg = f"Workflow missing required jobs: {missing_jobs}"
            raise ValueError(msg)

    def _validate_quality_job(self, parsed: dict[str, Any]) -> None:
        """Validate quality job has steps.

        Args:
            parsed: Parsed YAML content.

        Raises:
            ValueError: If quality job has no steps.
        """
        quality_job = parsed["jobs"].get("quality", {})
        if "steps" not in quality_job or not quality_job["steps"]:
            msg = "Quality job must have at least one step"
            raise ValueError(msg)

    def _validate_test_job(self, parsed: dict[str, Any]) -> None:
        """Validate test job has steps if present.

        Args:
            parsed: Parsed YAML content.

        Raises:
            ValueError: If test job exists but has no steps.

        Note:
            Test job is optional (Issue #165). Only validates if present.
        """
        test_job = parsed["jobs"].get("test")
        # Only validate if test job exists and has no steps
        if test_job is not None and ("steps" not in test_job or not test_job["steps"]):
            msg = "Test job must have at least one step"
            raise ValueError(msg)

    def _validate_and_parse(self, yaml_content: str) -> CIWorkflow:
        """Validate and parse generated YAML workflow.

        Args:
            yaml_content: Raw YAML content from generation.

        Returns:
            CIWorkflow with validation results.

        Raises:
            ValueError: If YAML is invalid.
        """
        try:
            # Strip markdown fences if present (AI sometimes adds them)
            clean_yaml = strip_markdown_fences(yaml_content)

            # Parse YAML to validate structure - use StringIO for cleanup
            with io.StringIO(clean_yaml) as yaml_stream:
                parsed = yaml.safe_load(yaml_stream)

            # Run all validations
            self._validate_structure(parsed)
            self._validate_name_field(parsed)
            self._validate_jobs_field(parsed)
            self._validate_jobs_type(parsed)
            self._validate_required_jobs(parsed)
            self._validate_quality_job(parsed)
            self._validate_test_job(parsed)

        except yaml.YAMLError as e:
            msg = f"Invalid YAML in generated workflow: {e}"
            raise ValueError(msg) from e
        except (KeyError, TypeError, ValueError) as e:
            msg = f"Workflow validation failed: {e}"
            raise ValueError(msg) from e
        else:
            return CIWorkflow(
                name=parsed.get("name", "CI"),
                content=clean_yaml,
                language=self.language,
                is_valid=True,
                error_message=None,
            )

    def generate(self) -> dict[str, Any]:
        """Generate complete CI infrastructure.

        This is the main entry point for BaseGenerator interface.
        Generates workflow and returns as dictionary.

        Returns:
            Dictionary with 'workflow' key containing CIWorkflow.

        Raises:
            GenerationError: If generation fails.
        """
        workflow = self.generate_workflow()

        return {
            "workflow": workflow,
            "language": self.language,
            "framework": self.framework,
        }

    @staticmethod
    def get_supported_languages() -> list[str]:
        """Get list of supported languages.

        Returns:
            List of supported language identifiers.
        """
        return sorted(LANGUAGE_CONFIGS.keys())

    @staticmethod
    def get_language_config(language: str) -> dict[str, Any]:
        """Get configuration for a specific language.

        Args:
            language: Language identifier (python, typescript, go, etc.).

        Returns:
            Language configuration dictionary.

        Raises:
            ValueError: If language is not supported.
        """
        language = language.lower()
        if language not in LANGUAGE_CONFIGS:
            msg = f"Unsupported language: {language}"
            raise ValueError(msg)

        return LANGUAGE_CONFIGS[language].copy()
