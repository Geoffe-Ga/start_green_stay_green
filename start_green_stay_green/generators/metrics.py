"""Quality metrics dashboard generator.

Generates quality metrics tracking configuration per MAXIMUM_QUALITY_ENGINEERING.md
Part 9.1. Supports code coverage, mutation testing, complexity analysis, and more
across multiple programming languages.
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
import html
import logging
from pathlib import Path
import re
from typing import Any
from typing import TYPE_CHECKING
import warnings

import yaml

from start_green_stay_green.generators.base import BaseGenerator

if TYPE_CHECKING:
    from start_green_stay_green.ai.orchestrator import AIOrchestrator


logger = logging.getLogger(__name__)

# Constants
MAX_PERCENTAGE_THRESHOLD = 100

# Security: Project name validation pattern (alphanumeric, hyphens, underscores only)
PROJECT_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

# Security: Dangerous paths that should never be used as output directories
DANGEROUS_PATHS = {
    "/etc",
    "/sys",
    "/proc",
    "/dev",
    "/boot",
    "/root",
    "/bin",
    "/sbin",
    "/usr/bin",
    "/usr/sbin",
    "/var/run",
    "/var/log",
    "~/.ssh",
    "~/.gnupg",
    "/home/.ssh",
    "/Users/.ssh",
}


def _load_precommit_repos(config_path: Path) -> list[object]:
    """Load the ``repos`` list from a pre-commit config, degrading to ``[]``.

    Args:
        config_path: Path to a ``.pre-commit-config.yaml`` file.

    Returns:
        The ``repos`` list, or an empty list when the file is absent,
        unreadable, or malformed.
    """
    if not config_path.is_file():
        return []

    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return []

    repos = data.get("repos") if isinstance(data, dict) else None
    return repos if isinstance(repos, list) else []


def _repo_hook_count(repo: object) -> int:
    """Return the number of hooks declared by a single pre-commit repo entry.

    Args:
        repo: A single entry from the pre-commit ``repos`` list.

    Returns:
        Hook count for the entry, or ``0`` when it is malformed.
    """
    if not isinstance(repo, dict):
        return 0
    hooks = repo.get("hooks")
    return len(hooks) if isinstance(hooks, list) else 0


def count_precommit_hooks(config_path: Path) -> int:
    """Count the total number of hooks in a pre-commit config file.

    Canonical, public hook-counting helper. Sums the ``hooks`` entries
    across every ``repos`` entry in a ``.pre-commit-config.yaml``. Missing,
    empty, or malformed configs degrade gracefully to ``0`` so callers (the
    dashboard generator and ``scripts/collect_metrics.py``) can still render
    a meaningful Pre-Commit Status card without duplicating this logic.

    Args:
        config_path: Path to a ``.pre-commit-config.yaml`` file.

    Returns:
        Total hook count, or ``0`` when the file is absent or has no hooks.
    """
    repos = _load_precommit_repos(config_path)
    return sum(_repo_hook_count(repo) for repo in repos)


def precommit_status(
    total_hooks: int, passing_hooks: int | None = None
) -> dict[str, object]:
    """Build the canonical Pre-Commit Status dict for the metrics dashboard.

    Single source of truth (Issue #154 DRY consolidation) for the
    ``precommit_status`` mapping consumed by the dashboard's Pre-Commit
    Status card. Both ``start_green_stay_green.cli._initial_precommit_status``
    and ``scripts/collect_metrics.py`` delegate here instead of rebuilding the
    ``total_hooks``/``passing_hooks``/``percentage``/``status`` fields
    themselves.

    When ``total_hooks`` is ``0`` (no ``.pre-commit-config.yaml`` found) the
    status is ``"unknown"`` so the dashboard renders the gray "N/A" no-data
    treatment instead of a red FAILING card. Otherwise the status is
    ``"passing"`` and the percentage reflects ``passing_hooks / total_hooks``.

    Args:
        total_hooks: Total hooks counted from ``.pre-commit-config.yaml``.
        passing_hooks: Hooks treated as passing. Defaults to ``total_hooks``
            (configured hooks are assumed passing for the snapshot).

    Returns:
        A ``precommit_status`` mapping with ``total_hooks``,
        ``passing_hooks``, ``percentage`` and ``status`` keys.
    """
    if passing_hooks is None:
        passing_hooks = total_hooks
    has_hooks = total_hooks > 0
    percentage = (passing_hooks / total_hooks * 100) if has_hooks else 0.0
    return {
        "total_hooks": total_hooks,
        "passing_hooks": passing_hooks,
        "percentage": percentage,
        "status": "passing" if has_hooks else "unknown",
    }


def _workflow_job_count(workflow_path: Path) -> int:
    """Return the number of jobs declared in a single workflow file.

    Args:
        workflow_path: Path to a GitHub Actions workflow YAML file.

    Returns:
        Number of entries in the workflow's ``jobs`` mapping, or ``0``
        when the file is unreadable, malformed, or has no ``jobs`` mapping.
    """
    try:
        data = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return 0

    jobs = data.get("jobs") if isinstance(data, dict) else None
    return len(jobs) if isinstance(jobs, dict) else 0


def count_ci_jobs(workflows_dir: Path) -> int:
    """Count GitHub Actions jobs across all workflow files in a directory.

    Canonical, public job-counting helper (Issue #159). Sums the ``jobs``
    entries across every ``*.yml``/``*.yaml`` file in
    ``.github/workflows/``. A missing directory, malformed YAML, or a
    workflow without a ``jobs`` mapping degrades gracefully to ``0`` so
    callers (the dashboard generator, ``start_green_stay_green.cli`` and
    ``scripts/collect_metrics.py``) can still render a meaningful CI Status
    card without duplicating this logic.

    Args:
        workflows_dir: Path to a ``.github/workflows`` directory.

    Returns:
        Total job count, or ``0`` when the directory is absent or contains
        no parseable workflow jobs.
    """
    if not workflows_dir.is_dir():
        return 0

    workflow_files = sorted(
        [*workflows_dir.glob("*.yml"), *workflows_dir.glob("*.yaml")]
    )
    return sum(_workflow_job_count(path) for path in workflow_files)


def _ci_status_label(total_jobs: int, passing_jobs: int | None) -> str:
    """Derive the CI status label from job counts.

    Args:
        total_jobs: Total CI jobs counted.
        passing_jobs: Successful jobs, or ``None`` when pass/fail data is
            unavailable (static workflow counting).

    Returns:
        ``"unknown"`` when there is no pass/fail data or no jobs,
        ``"passing"`` when every job succeeded, ``"failing"`` otherwise.
    """
    if passing_jobs is None or total_jobs <= 0:
        return "unknown"
    return "passing" if passing_jobs >= total_jobs else "failing"


def ci_status(
    total_jobs: int,
    passing_jobs: int | None = None,
    *,
    run_url: str | None = None,
) -> dict[str, object]:
    """Build the canonical CI Status dict for the metrics dashboard.

    Single source of truth (Issue #159) for the ``ci_status`` mapping
    consumed by the dashboard's CI Status card. Both
    ``start_green_stay_green.cli`` and ``scripts/collect_metrics.py``
    delegate here instead of rebuilding the
    ``total_jobs``/``passing_jobs``/``percentage``/``status`` fields.

    When ``passing_jobs`` is ``None`` (jobs were counted statically from
    workflow files, so pass/fail data is unavailable) or ``total_jobs`` is
    ``0`` (no workflows found, or the GitHub API was unreachable), the
    status is ``"unknown"`` so the dashboard renders the gray "N/A" no-data
    treatment instead of a red FAILING card. Otherwise the status is
    ``"passing"`` when every job succeeded and ``"failing"`` when any job
    did not.

    Args:
        total_jobs: Total CI jobs counted (statically or from the API).
        passing_jobs: Jobs whose conclusion was ``success``, or ``None``
            when pass/fail data is unavailable (static counting).
        run_url: HTML URL of the workflow run the counts came from, when
            the GitHub API supplied one. Omitted from the result if
            ``None``.

    Returns:
        A ``ci_status`` mapping with ``total_jobs``, ``passing_jobs``,
        ``percentage`` and ``status`` keys, plus ``run_url`` when provided.
    """
    status = _ci_status_label(total_jobs, passing_jobs)
    resolved_passing = passing_jobs if passing_jobs is not None else 0
    percentage = (resolved_passing / total_jobs * 100) if total_jobs > 0 else 0.0

    result: dict[str, object] = {
        "total_jobs": total_jobs,
        "passing_jobs": resolved_passing,
        "percentage": percentage,
        "status": status,
    }
    if run_url is not None:
        result["run_url"] = run_url
    return result


@dataclass(frozen=True)
class MetricConfig:
    """Configuration for a single quality metric.

    Attributes:
        name: Metric name (e.g., "Code Coverage").
        threshold: Quality threshold (e.g., "≥90%").
        tool: Tool used to measure (e.g., "pytest-cov").
        enabled: Whether metric is enabled for this project.
        badge_available: Whether GitHub badge can be generated.
        ci_enforced: Whether CI should enforce threshold.
    """

    name: str
    threshold: str
    tool: str
    enabled: bool = True
    badge_available: bool = True
    ci_enforced: bool = True


@dataclass
class MetricsGenerationConfig:
    """Configuration for metrics generation.

    Attributes:
        language: Target programming language.
        project_name: Name of the project.
        coverage_threshold: Code coverage threshold (0-100).
        branch_coverage_threshold: Branch coverage threshold (0-100).
        mutation_threshold: Mutation score threshold (0-100).
        complexity_threshold: Max cyclomatic complexity per function.
        cognitive_complexity_threshold: Max cognitive complexity.
        maintainability_threshold: Min maintainability index.
        debt_ratio_threshold: Max technical debt ratio (0-100).
        doc_coverage_threshold: Documentation coverage threshold (0-100).
        dependency_freshness_days: Max dependency age in days.
        precommit_hooks_total: Total number of pre-commit hooks configured
            (derived from ``.pre-commit-config.yaml``). Rendered as the
            denominator of the Pre-Commit Status card's ``X/Y Hooks``
            threshold. Defaults to 0 when no config is available.
        ci_jobs_total: Total number of CI jobs configured (derived from
            ``.github/workflows/*.yml``). Rendered as the denominator of
            the CI Status card's ``X/Y Jobs`` threshold. Defaults to 0
            when no workflows are available.
        enable_sonarqube: Whether to generate SonarQube config.
        enable_badges: Whether to generate GitHub badges.
        enable_dashboard: Whether to generate dashboard template.
    """

    language: str
    project_name: str
    coverage_threshold: int = 90
    branch_coverage_threshold: int = 85
    mutation_threshold: int = 80
    complexity_threshold: int = 10
    cognitive_complexity_threshold: int = 15
    maintainability_threshold: int = 20
    debt_ratio_threshold: int = 5
    doc_coverage_threshold: int = 95
    dependency_freshness_days: int = 30
    precommit_hooks_total: int = 0
    ci_jobs_total: int = 0
    enable_sonarqube: bool = False
    enable_badges: bool = True
    enable_dashboard: bool = True


@dataclass
class MetricsGenerationResult:
    """Result from metrics generation.

    Attributes:
        metrics_config: Generated metrics configuration.
        sonarqube_config: SonarQube configuration (if enabled).
        badges: List of GitHub badge markdown strings.
        dashboard_template: Dashboard HTML template (if enabled).
        ci_config: CI integration snippets.
    """

    metrics_config: dict[str, Any]
    sonarqube_config: str | None = None
    badges: list[str] = field(default_factory=list)
    dashboard_template: str | None = None
    ci_config: dict[str, Any] = field(default_factory=dict)


# Metric definitions per MAXIMUM_QUALITY_ENGINEERING.md Part 9.1
STANDARD_METRICS = {
    "code_coverage": MetricConfig(
        name="Code Coverage",
        threshold="≥90%",
        tool="pytest-cov / jest",
        badge_available=True,
        ci_enforced=True,
    ),
    "branch_coverage": MetricConfig(
        name="Branch Coverage",
        threshold="≥85%",
        tool="pytest-cov / jest",
        badge_available=True,
        ci_enforced=True,
    ),
    "mutation_score": MetricConfig(
        name="Mutation Score",
        threshold="≥80%",
        tool="mutmut / stryker",
        badge_available=False,
        ci_enforced=False,  # Periodic quality gate, not continuous
    ),
    "cyclomatic_complexity": MetricConfig(
        name="Cyclomatic Complexity",
        threshold="≤10",
        tool="radon / eslint",
        badge_available=False,
        ci_enforced=True,
    ),
    "cognitive_complexity": MetricConfig(
        name="Cognitive Complexity",
        threshold="≤15",
        tool="sonarqube",
        badge_available=False,
        ci_enforced=False,
    ),
    "maintainability_index": MetricConfig(
        name="Maintainability Index",
        threshold="≥20",
        tool="radon",
        badge_available=False,
        ci_enforced=True,
    ),
    "technical_debt_ratio": MetricConfig(
        name="Technical Debt Ratio",
        threshold="≤5%",
        tool="sonarqube",
        badge_available=True,
        ci_enforced=False,
    ),
    "documentation_coverage": MetricConfig(
        name="Documentation Coverage",
        threshold="≥95%",
        tool="pydocstyle / ruff D rules",
        badge_available=False,
        ci_enforced=False,
    ),
    "dependency_freshness": MetricConfig(
        name="Dependency Freshness",
        threshold="≤30 days",
        tool="npm-check-updates / pip-audit",
        badge_available=False,
        ci_enforced=False,
    ),
    "security_vulnerabilities": MetricConfig(
        name="Security Vulnerabilities",
        threshold="0 critical/high",
        tool="pip-audit / npm audit",
        badge_available=True,
        ci_enforced=True,
    ),
}


# Language-specific tool mappings
LANGUAGE_TOOLS: dict[str, dict[str, str]] = {
    "python": {
        "coverage": "pytest-cov",
        "mutation": "mutmut",
        "complexity": "radon",
        "documentation": "pydocstyle",
        "security": "pip-audit",
        "dependency_check": "pip-audit",
    },
    "typescript": {
        "coverage": "jest",
        "mutation": "stryker",
        "complexity": "eslint",
        "documentation": "typedoc",
        "security": "npm audit",
        "dependency_check": "npm-check-updates",
    },
    "javascript": {
        "coverage": "jest",
        "mutation": "stryker",
        "complexity": "eslint",
        "documentation": "jsdoc",
        "security": "npm audit",
        "dependency_check": "npm-check-updates",
    },
    "go": {
        "coverage": "go test -cover",
        "mutation": "gremlins",
        "complexity": "golangci-lint (gocyclo)",
        "documentation": "godoc",
        "security": "govulncheck + golangci-lint (gosec)",
        "dependency_check": "go list -u -m all",
    },
    "rust": {
        "coverage": "cargo-llvm-cov",
        "mutation": "cargo-mutants",
        "complexity": "lizard (CCN)",
        "documentation": "rustdoc",
        "security": "cargo-audit",
        "dependency_check": "cargo-outdated",
    },
    "swift": {
        "coverage": "swift test --enable-code-coverage + llvm-cov",
        "mutation": "muter",
        "complexity": "swiftlint (cyclomatic_complexity)",
        "documentation": "swift-docc",
        "security": "osv-scanner + periphery",
        "dependency_check": "swift package update --dry-run",
    },
    "kotlin": {
        "coverage": "kover (./gradlew koverVerifyDebug)",
        "mutation": "pitest",
        "complexity": "detekt (CyclomaticComplexMethod)",
        "documentation": "dokka",
        "security": "detekt (potential-bugs) + gitleaks",
        "dependency_check": "osv-scanner (Gradle lockfile)",
    },
    # C/C++ (#362): coverage is the gcov/gcovr pipeline wired through the
    # generated CMakeLists.txt ENABLE_COVERAGE option and gated by
    # scripts/test.sh --coverage. Mutation testing (mull, the maintained
    # LLVM-based mutator) is a periodic gate like pitest/muter, not a
    # per-commit hook. Each tool appears in exactly one category:
    # complexity is lizard's (clang-tidy does not duplicate the gate) and
    # security is cppcheck + flawfinder per the issue's tooling list.
    "cpp": {
        "coverage": "gcovr (cmake -DENABLE_COVERAGE=ON + ctest)",
        "mutation": "mull",
        "complexity": "lizard (CCN)",
        "documentation": "doxygen",
        "security": "cppcheck + flawfinder",
        "dependency_check": "osv-scanner (Conan lockfile)",
    },
    # Java (#367): every gate is a Maven goal backed by the #366 pom.
    # Coverage is the pom's JaCoCo plugin (the >=90% bound lives at
    # plugin level in pom.xml); PMD's CyclomaticComplexity rule (via the
    # pmd-ruleset.xml companion) owns the <=10 complexity gate, so
    # Checkstyle does not duplicate it. pitest is a periodic mutation
    # gate like mull/muter, not a per-commit hook. Each tool appears in
    # exactly one category: SpotBugs owns security (scripts/security.sh)
    # and osv-scanner owns dependency CVE scanning.
    "java": {
        "coverage": "JaCoCo (mvn jacoco:check)",
        "mutation": "pitest",
        "complexity": "PMD (CyclomaticComplexity, pmd-ruleset.xml)",
        "documentation": "javadoc",
        "security": "SpotBugs (mvn spotbugs:check)",
        "dependency_check": "osv-scanner (CycloneDX SBOM)",
    },
    # C# (#370): coverage is Coverlet, activated by
    # /p:CollectCoverage=true with the >=90% bound living in the
    # generated csproj (the JaCoCo/Kover manifest-owned precedent).
    # The Roslyn CA1502 rule owns the <=10 complexity gate (threshold
    # in CodeMetricsConfig.txt, enabled via .editorconfig). Stryker.NET
    # is a periodic mutation gate like pitest/mull/muter, not a
    # per-commit hook. Each tool appears in exactly one category:
    # SecurityCodeScan owns source-level security (it runs as a Roslyn
    # analyzer inside every build) and the dotnet CLI's vulnerable-
    # package listing owns dependency CVE scanning.
    "csharp": {
        "coverage": "Coverlet (dotnet test /p:CollectCoverage=true)",
        "mutation": "Stryker.NET (dotnet stryker)",
        "complexity": "Roslyn CA1502 (CodeMetricsConfig.txt)",
        "documentation": "DocFX",
        "security": "SecurityCodeScan (Roslyn analyzer)",
        "dependency_check": "dotnet list package --vulnerable --include-transitive",
    },
    # Ruby (#373): coverage is SimpleCov, activated by COVERAGE=true
    # with the >=90% bound living in spec/spec_helper.rb (the
    # manifest-owned precedent of the JaCoCo/Kover/Coverlet gates).
    # RuboCop's Metrics/CyclomaticComplexity cop owns the <=10
    # complexity gate (.rubocop.yml is its single home; flog is the
    # documented standalone alternative). mutant is a periodic mutation
    # gate like pitest/mull/muter/Stryker, not a per-commit hook. Each
    # tool appears in exactly one category: bundler-audit owns security
    # (dependency CVEs against the ruby-advisory-db — RuboCop's
    # Security cop department runs inside the complexity/lint pass and
    # Brakeman applies only once Rails is adopted, so neither is
    # double-listed here) and `bundle outdated` owns dependency
    # staleness (the cargo-outdated/npm-check-updates analogue).
    "ruby": {
        "coverage": "SimpleCov (COVERAGE=true bundle exec rspec)",
        "mutation": "mutant (bundle exec mutant run)",
        "complexity": "RuboCop Metrics/CyclomaticComplexity (.rubocop.yml)",
        "documentation": "YARD",
        "security": "bundler-audit (bundle exec bundler-audit check)",
        "dependency_check": "bundle outdated",
    },
}


class MetricsGenerator(BaseGenerator):
    """Generate quality metrics tracking configuration.

    Creates comprehensive quality metrics dashboard configuration including:
    - Metrics tracking for 10 quality dimensions
    - SonarQube configuration (optional)
    - GitHub badge generation
    - Dashboard HTML template
    - CI integration configuration

    Attributes:
        orchestrator: Optional AI orchestrator for customization.
        config: Configuration for metrics generation.
    """

    def __init__(
        self,
        orchestrator: AIOrchestrator | None,
        config: MetricsGenerationConfig,
    ) -> None:
        """Initialize MetricsGenerator.

        Args:
            orchestrator: Deprecated. The metrics generator is fully
                deterministic; this parameter is retained for source
                compatibility (every existing caller passes either an
                orchestrator or :data:`None` here as the first
                positional arg) and is ignored. Passing a non-``None``
                value emits a :class:`DeprecationWarning`. The parameter
                will be removed in the Phase 3 cleanup of
                plans/2026-05-03-claude-init-optimization-roadmap.md.
            config: Configuration for metrics generation. Required;
                the type system enforces that callers pass a real
                :class:`MetricsGenerationConfig`.

        Raises:
            ValueError: If ``config`` fails its own validation
                (:meth:`_validate_config`).
        """
        if orchestrator is not None:
            warnings.warn(
                "MetricsGenerator's 'orchestrator' parameter is "
                "deprecated and will be removed in Phase 3 of the "
                "optimization roadmap. The generator is fully "
                "deterministic; pass None instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        self.orchestrator = orchestrator
        self.config = config
        self._validate_config()

    def _validate_threshold(self, value: int, name: str) -> None:
        """Validate a threshold value is within valid range.

        Args:
            value: Threshold value to validate
            name: Name of threshold for error messages

        Raises:
            ValueError: If threshold is out of range.
        """
        if not 0 <= value <= MAX_PERCENTAGE_THRESHOLD:
            msg = f"{name} threshold must be between 0 and {MAX_PERCENTAGE_THRESHOLD}"
            raise ValueError(msg)

    def _validate_non_negative(self, value: int, name: str) -> None:
        """Validate that a value is non-negative.

        Args:
            value: Value to validate
            name: Name of value for error messages

        Raises:
            ValueError: If value is negative.
        """
        if value < 0:
            msg = f"{name} must be non-negative (got {value})"
            raise ValueError(msg)

    def _validate_project_name(self, project_name: str) -> None:
        """Validate project name for security (prevent injection attacks).

        Args:
            project_name: Project name to validate

        Raises:
            ValueError: If project name contains invalid characters.
        """
        if not PROJECT_NAME_PATTERN.match(project_name):
            msg = (
                f"Invalid project name '{project_name}'. "
                "Project names must contain only alphanumeric characters, "
                "hyphens, and underscores."
            )
            raise ValueError(msg)

    def _validate_output_dir(self, output_dir: Path) -> None:
        """Validate output directory to prevent path traversal attacks.

        Args:
            output_dir: Output directory to validate

        Raises:
            ValueError: If output directory is a dangerous system path.
        """
        # Resolve to absolute path
        resolved_path = output_dir.resolve()

        # Check against dangerous paths using proper path ancestry
        for dangerous_path in DANGEROUS_PATHS:
            dangerous_resolved = Path(dangerous_path).expanduser().resolve()
            if resolved_path == dangerous_resolved or resolved_path.is_relative_to(
                dangerous_resolved
            ):
                msg = (
                    f"Output directory '{output_dir}' resolves to dangerous "
                    f"system path '{resolved_path}'. "
                    "Cannot write to system directories."
                )
                raise ValueError(msg)

    def _validate_config(self) -> None:
        """Validate metrics generation configuration.

        Raises:
            ValueError: If configuration is invalid.
        """
        if not self.config.language:
            msg = "Language cannot be empty"
            raise ValueError(msg)

        if not self.config.project_name:
            msg = "Project name cannot be empty"
            raise ValueError(msg)

        # Security: Validate project name (prevent injection)
        self._validate_project_name(self.config.project_name)

        if self.config.language not in LANGUAGE_TOOLS:
            msg = f"Unsupported language: {self.config.language}"
            raise ValueError(msg)

        # Validate percentage-based threshold ranges (0-100)
        self._validate_threshold(self.config.coverage_threshold, "Coverage")
        self._validate_threshold(
            self.config.branch_coverage_threshold, "Branch coverage"
        )
        self._validate_threshold(self.config.mutation_threshold, "Mutation")
        self._validate_threshold(
            self.config.debt_ratio_threshold, "Technical debt ratio"
        )
        self._validate_threshold(
            self.config.doc_coverage_threshold, "Documentation coverage"
        )

        # Validate non-percentage thresholds (must be non-negative)
        self._validate_non_negative(
            self.config.complexity_threshold, "Cyclomatic complexity threshold"
        )
        self._validate_non_negative(
            self.config.cognitive_complexity_threshold,
            "Cognitive complexity threshold",
        )
        self._validate_non_negative(
            self.config.maintainability_threshold, "Maintainability index threshold"
        )
        self._validate_non_negative(
            self.config.dependency_freshness_days, "Dependency freshness days"
        )
        self._validate_non_negative(
            self.config.precommit_hooks_total, "Pre-commit hooks total"
        )
        self._validate_non_negative(self.config.ci_jobs_total, "CI jobs total")

    @staticmethod
    def count_precommit_hooks(config_path: Path) -> int:
        """Count the total number of hooks in a pre-commit config file.

        Thin wrapper around the canonical module-level
        :func:`count_precommit_hooks`, retained for callers that reach the
        helper through the generator class. See that function for behavior.

        Args:
            config_path: Path to a ``.pre-commit-config.yaml`` file.

        Returns:
            Total hook count, or ``0`` when the file is absent or has no
            hooks.
        """
        return count_precommit_hooks(config_path)

    def _get_tool_for_language(self, metric_type: str) -> str:
        """Get appropriate tool for language and metric type.

        Args:
            metric_type: Type of metric (coverage, mutation, etc.).

        Returns:
            Tool name for the specified metric type.
        """
        tools = LANGUAGE_TOOLS.get(self.config.language, {})
        return tools.get(metric_type, "unknown")

    def _generate_metrics_config(self) -> dict[str, Any]:
        """Generate metrics configuration dictionary.

        Returns:
            Metrics configuration with all thresholds and tools.
        """
        return {
            "project": self.config.project_name,
            "language": self.config.language,
            "metrics": {
                "code_coverage": {
                    "enabled": True,
                    "threshold": self.config.coverage_threshold,
                    "tool": self._get_tool_for_language("coverage"),
                    "enforce_in_ci": True,
                },
                "branch_coverage": {
                    "enabled": True,
                    "threshold": self.config.branch_coverage_threshold,
                    "tool": self._get_tool_for_language("coverage"),
                    "enforce_in_ci": True,
                },
                "mutation_score": {
                    "enabled": True,
                    "threshold": self.config.mutation_threshold,
                    "tool": self._get_tool_for_language("mutation"),
                    "enforce_in_ci": False,  # Periodic quality gate
                    "notes": "Run periodically for critical infrastructure",
                },
                "cyclomatic_complexity": {
                    "enabled": True,
                    "threshold": self.config.complexity_threshold,
                    "tool": self._get_tool_for_language("complexity"),
                    "enforce_in_ci": True,
                },
                "cognitive_complexity": {
                    "enabled": self.config.enable_sonarqube,
                    "threshold": self.config.cognitive_complexity_threshold,
                    "tool": "sonarqube",
                    "enforce_in_ci": False,
                },
                "maintainability_index": {
                    "enabled": self.config.language == "python",
                    "threshold": self.config.maintainability_threshold,
                    "tool": "radon",
                    "enforce_in_ci": True,
                },
                "technical_debt_ratio": {
                    "enabled": self.config.enable_sonarqube,
                    "threshold": self.config.debt_ratio_threshold,
                    "tool": "sonarqube",
                    "enforce_in_ci": False,
                },
                "documentation_coverage": {
                    "enabled": True,
                    "threshold": self.config.doc_coverage_threshold,
                    "tool": self._get_tool_for_language("documentation"),
                    "enforce_in_ci": True,
                },
                "dependency_freshness": {
                    "enabled": True,
                    "threshold_days": self.config.dependency_freshness_days,
                    "tool": self._get_tool_for_language("dependency_check"),
                    "enforce_in_ci": False,
                },
                "security_vulnerabilities": {
                    "enabled": True,
                    "threshold": "0 critical/high",
                    "tool": self._get_tool_for_language("security"),
                    "enforce_in_ci": True,
                },
            },
        }

    def _generate_sonarqube_config(self) -> str | None:
        """Generate SonarQube configuration.

        Returns:
            SonarQube properties file content, or None if not enabled.
        """
        if not self.config.enable_sonarqube:
            return None

        config = [
            f"sonar.projectKey={self.config.project_name}",
            f"sonar.projectName={self.config.project_name}",
            "sonar.projectVersion=1.0",
            "",
            "# Source directories",
            "sonar.sources=.",
            "",
            "# Coverage",
            f"sonar.coverage.threshold={self.config.coverage_threshold}",
            "",
            "# Complexity thresholds",
            f"sonar.complexity.threshold={self.config.complexity_threshold}",
            (
                "sonar.cognitive.complexity.threshold="
                f"{self.config.cognitive_complexity_threshold}"
            ),
            "",
            "# Technical debt",
            f"sonar.debt.ratio.threshold={self.config.debt_ratio_threshold}",
            "",
        ]

        # Language-specific settings
        if self.config.language == "python":
            config.extend(
                [
                    "# Python settings",
                    "sonar.language=py",
                    "sonar.python.coverage.reportPaths=coverage.xml",
                    "sonar.python.version=3.11,3.12",
                ]
            )
        elif self.config.language in ("typescript", "javascript"):
            config.extend(
                [
                    "# JavaScript/TypeScript settings",
                    "sonar.language=js",
                    "sonar.javascript.lcov.reportPaths=coverage/lcov.info",
                ]
            )

        return "\n".join(config)

    def _generate_badges(self) -> list[str]:
        """Generate GitHub badge markdown strings.

        Returns:
            List of badge markdown strings for README.md.
        """
        if not self.config.enable_badges:
            return []

        project = self.config.project_name
        badges = []

        # Coverage badge
        badges.append(
            f"![Coverage](https://img.shields.io/codecov/c/github/{project}"
            f"?label=Coverage&threshold={self.config.coverage_threshold}%25)"
        )

        # Documentation badge (Python)
        if self.config.language == "python":
            badges.append(
                f"![Docs](https://img.shields.io/badge/docs-"
                f"{self.config.doc_coverage_threshold}%25-brightgreen)"
            )

        # Security and Quality badges
        badges.extend(
            [
                "![Security](https://img.shields.io/badge/security-passing-brightgreen)",
                "![Quality](https://img.shields.io/badge/quality-maximum-brightgreen)",
            ]
        )

        # SonarQube badge (if enabled)
        if self.config.enable_sonarqube:
            badges.append(
                f"![SonarQube](https://sonarcloud.io/api/project_badges/measure"
                f"?project={project}&metric=alert_status)"
            )

        return badges

    def _generate_dashboard_template(self) -> str | None:
        """Generate HTML dashboard template.

        Returns:
            HTML template for metrics dashboard, or None if not enabled.
        """
        if not self.config.enable_dashboard:
            return None

        # Security: HTML-escape project name to prevent XSS
        safe_project_name = html.escape(self.config.project_name)

        # Pre-Commit Status baseline: render all configured hooks as passing
        # (``X/Y Hooks``). The JS later overrides this from metrics.json.
        precommit_total = self.config.precommit_hooks_total
        precommit_threshold = f"{precommit_total}/{precommit_total} Hooks"

        # CI Status baseline (Issue #159): render all configured jobs as the
        # ``X/Y Jobs`` denominator. The JS later overrides this from
        # metrics.json (or grays the card out when status is unknown).
        ci_total = self.config.ci_jobs_total
        ci_threshold = f"{ci_total}/{ci_total} Jobs"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{safe_project_name} - Quality Metrics Dashboard</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto',
                         'Helvetica', 'Arial', sans-serif;
            background: #0d1117;
            color: #c9d1d9;
            padding: 2rem;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
        }}
        h1 {{
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
            color: #58a6ff;
        }}
        .subtitle {{
            color: #8b949e;
            margin-bottom: 2rem;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
            gap: 1.5rem;
            margin-bottom: 2rem;
        }}
        .metric-card {{
            background: #161b22;
            border: 1px solid #30363d;
            border-radius: 8px;
            padding: 1.5rem;
            transition: transform 0.2s, border-color 0.2s;
        }}
        .metric-card:hover {{
            transform: translateY(-2px);
            border-color: #58a6ff;
        }}
        .metric-name {{
            font-size: 0.875rem;
            color: #8b949e;
            margin-bottom: 0.5rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .metric-value {{
            font-size: 2rem;
            font-weight: bold;
            color: #58a6ff;
            margin-bottom: 0.5rem;
        }}
        .metric-threshold {{
            font-size: 0.875rem;
            color: #8b949e;
        }}
        .metric-status {{
            display: inline-block;
            padding: 0.25rem 0.5rem;
            border-radius: 4px;
            font-size: 0.75rem;
            font-weight: 600;
            margin-top: 0.5rem;
        }}
        .status-pass {{
            background: #238636;
            color: #fff;
        }}
        .status-warn {{
            background: #9e6a03;
            color: #fff;
        }}
        .status-fail {{
            background: #da3633;
            color: #fff;
        }}
        .status-unknown {{
            background: #30363d;
            color: #8b949e;
        }}
        .footer {{
            text-align: center;
            margin-top: 3rem;
            padding-top: 2rem;
            border-top: 1px solid #30363d;
            color: #8b949e;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{safe_project_name}</h1>
        <p class="subtitle">Quality Metrics Dashboard</p>

        <div class="metrics-grid">
            <div class="metric-card" id="precommit-status">
                <div class="metric-name">Pre-Commit Status</div>
                <div class="metric-value" id="precommit-value">--</div>
                <div class="metric-threshold">
                    Threshold:
                    <span id="precommit-threshold">{precommit_threshold}</span>
                </div>
                <div class="metric-status status-pass" id="precommit-status-badge">
                    PASSING
                </div>
            </div>

            <div class="metric-card" id="ci-status">
                <div class="metric-name">CI Status</div>
                <div class="metric-value" id="ci-value">--</div>
                <div class="metric-threshold">
                    Threshold:
                    <span id="ci-threshold">{ci_threshold}</span>
                </div>
                <div class="metric-status status-pass" id="ci-status-badge">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Code Coverage</div>
                <div class="metric-value" id="coverage-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≥{self.config.coverage_threshold}%
                </div>
                <div class="metric-status status-pass" id="coverage-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Branch Coverage</div>
                <div class="metric-value" id="branch-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≥{self.config.branch_coverage_threshold}%
                </div>
                <div class="metric-status status-pass" id="branch-status">PASSING</div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Mutation Score</div>
                <div class="metric-value" id="mutation-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≥{self.config.mutation_threshold}%
                </div>
                <div class="metric-status status-pass" id="mutation-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Cyclomatic Complexity</div>
                <div class="metric-value" id="complexity-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≤{self.config.complexity_threshold}
                </div>
                <div class="metric-status status-pass" id="complexity-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Documentation Coverage</div>
                <div class="metric-value" id="docs-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≥{self.config.doc_coverage_threshold}%
                </div>
                <div class="metric-status status-pass" id="docs-status">PASSING</div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Security Issues</div>
                <div class="metric-value" id="security-value">--</div>
                <div class="metric-threshold">Threshold: 0 critical/high</div>
                <div class="metric-status status-pass" id="security-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Maintainability Index</div>
                <div class="metric-value" id="maintainability-value">--</div>
                <div class="metric-threshold">
                    Threshold: ≥{self.config.maintainability_threshold}
                </div>
                <div class="metric-status status-pass" id="maintainability-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Lint Violations</div>
                <div class="metric-value" id="lint-value">--</div>
                <div class="metric-threshold">Threshold: 0</div>
                <div class="metric-status status-pass" id="lint-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Type Errors</div>
                <div class="metric-value" id="typecheck-value">--</div>
                <div class="metric-threshold">Threshold: 0</div>
                <div class="metric-status status-pass" id="typecheck-status">
                    PASSING
                </div>
            </div>

            <div class="metric-card">
                <div class="metric-name">Test Count</div>
                <div class="metric-value" id="tests-value">--</div>
                <div class="metric-threshold">Threshold: All passing</div>
                <div class="metric-status status-pass" id="tests-status">
                    PASSING
                </div>
            </div>
        </div>

        <div class="footer">
            <p>Generated by Start Green Stay Green</p>
            <p>Last updated: <span id="last-updated">--</span></p>
        </div>
    </div>

    <script>
        // Production workflow: Fetch metrics from CI artifacts
        // Supports: local metrics.json, GitHub Pages, or GitHub Actions artifacts

        async function loadMetrics() {{
            try {{
                // Try to load from local metrics.json (same directory as dashboard)
                const response = await fetch('metrics.json');
                if (!response.ok) {{
                    throw new Error(`HTTP ${{response.status}}`);
                }}

                const data = await response.json();
                updateDashboard(data);
            }} catch (error) {{
                console.warn('Could not load metrics.json:', error.message);
                // Fallback: Show placeholder or error state
                updatePlaceholder();
            }}
        }}

        function updateDashboard(data) {{
            const metrics = data.metrics;
            const thresholds = data.thresholds;

            // Update timestamp
            document.getElementById('last-updated').textContent =
                new Date(data.timestamp).toLocaleString();

            // Pre-Commit Status (index 0): green 100%, yellow 90-99%, red <90%
            updatePrecommitStatus(metrics.precommit_status);

            // CI Status (index 1): green 100%, yellow 85-99%, red <85%
            updateCIStatus(metrics.ci_status);

            // Coverage
            if (metrics.coverage !== undefined) {{
                if (metrics.coverage === null) {{
                    document.getElementById('coverage-value').textContent = 'N/A';
                    updateStatus('coverage', 'N/A', false);
                }} else {{
                    updateMetric('coverage', metrics.coverage, '%',
                        metrics.coverage >= thresholds.coverage);
                }}
            }}

            // Branch Coverage
            if (metrics.branch_coverage !== undefined) {{
                if (metrics.branch_coverage === null) {{
                    document.getElementById('branch-value').textContent = 'N/A';
                    updateStatus('branch', 'N/A', false);
                }} else {{
                    updateMetric('branch', metrics.branch_coverage, '%',
                        metrics.branch_coverage >= thresholds.branch_coverage);
                }}
            }}

            // Mutation Score (Issue #217): null (no .mutmut-cache in CI)
            // renders the gray N/A treatment via updateStatus, never red.
            if (metrics.mutation_score !== undefined) {{
                if (metrics.mutation_score === null) {{
                    document.getElementById('mutation-value').textContent = 'N/A';
                    updateStatus('mutation', 'N/A', false);
                }} else {{
                    updateMetric('mutation', metrics.mutation_score, '%',
                        metrics.mutation_score >= thresholds.mutation_score);
                }}
            }}

            // Complexity
            if (metrics.complexity_avg !== undefined) {{
                if (metrics.complexity_avg === null) {{
                    document.getElementById('complexity-value').textContent = 'N/A';
                    updateStatus('complexity', 'N/A', false);
                }} else {{
                    updateMetric('complexity', metrics.complexity_avg, '',
                        metrics.complexity_avg <= thresholds.complexity);
                }}
            }}

            // Documentation Coverage (Issue #217): sourced from
            // metrics-docs.sh (ruff D rules); null renders gray N/A.
            if (metrics.docs_coverage !== undefined) {{
                if (metrics.docs_coverage === null) {{
                    document.getElementById('docs-value').textContent = 'N/A';
                    updateStatus('docs', 'N/A', false);
                }} else {{
                    updateMetric('docs', metrics.docs_coverage, '%',
                        metrics.docs_coverage >= thresholds.docs_coverage);
                }}
            }}

            // Security
            if (metrics.security_issues !== undefined) {{
                if (metrics.security_issues === null) {{
                    document.getElementById('security-value').textContent = 'N/A';
                    updateStatus('security', 'N/A', false);
                }} else {{
                    const elem = document.getElementById('security-value');
                    elem.textContent = metrics.security_issues;
                    updateStatus('security',
                        metrics.security_issues === 0 ? 'PASSING' : 'FAILING',
                        metrics.security_issues === 0);
                }}
            }}

            // Maintainability Index
            if (metrics.maintainability_avg !== undefined) {{
                if (metrics.maintainability_avg === null) {{
                    const mv = document.getElementById('maintainability-value');
                    mv.textContent = 'N/A';
                    updateStatus('maintainability', 'N/A', false);
                }} else {{
                    const t = thresholds.maintainability || 20;
                    updateMetric('maintainability',
                        metrics.maintainability_avg, '',
                        metrics.maintainability_avg >= t);
                }}
            }}

            // Lint Violations
            if (metrics.lint_violations !== undefined) {{
                if (metrics.lint_violations === null) {{
                    document.getElementById('lint-value').textContent = 'N/A';
                    updateStatus('lint', 'N/A', false);
                }} else {{
                    const elem = document.getElementById('lint-value');
                    elem.textContent = metrics.lint_violations;
                    updateStatus('lint',
                        metrics.lint_violations === 0 ? 'PASSING' : 'FAILING',
                        metrics.lint_violations === 0);
                }}
            }}

            // Type Errors
            if (metrics.type_errors !== undefined) {{
                if (metrics.type_errors === null) {{
                    document.getElementById('typecheck-value').textContent = 'N/A';
                    updateStatus('typecheck', 'N/A', false);
                }} else {{
                    const elem = document.getElementById('typecheck-value');
                    elem.textContent = metrics.type_errors;
                    updateStatus('typecheck',
                        metrics.type_errors === 0 ? 'PASSING' : 'FAILING',
                        metrics.type_errors === 0);
                }}
            }}

            // Test Count
            if (metrics.tests_total !== undefined) {{
                if (metrics.tests_total === null) {{
                    document.getElementById('tests-value').textContent = 'N/A';
                    updateStatus('tests', 'N/A', false);
                }} else {{
                    const elem = document.getElementById('tests-value');
                    const failed = metrics.tests_failed || 0;
                    elem.textContent = metrics.tests_total +
                        (failed > 0 ? ' (' + failed + ' failed)' : '');
                    updateStatus('tests',
                        failed === 0 ? 'PASSING' : 'FAILING',
                        failed === 0);
                }}
            }}
        }}

        function updatePrecommitStatus(precommit) {{
            const valueElem = document.getElementById('precommit-value');
            const thresholdElem = document.getElementById('precommit-threshold');
            const badgeElem =
                document.getElementById('precommit-status-badge');

            // No-data guard (Issue #154): when there is no precommit data, or
            // the status is 'unknown' (no .pre-commit-config.yaml), render the
            // gray N/A treatment BEFORE the percentage thresholds so a 0%
            // unknown card does not fall through to red FAILING.
            if (!precommit || precommit.status === 'unknown') {{
                valueElem.textContent = 'N/A';
                thresholdElem.textContent = 'No data';
                badgeElem.textContent = 'N/A';
                badgeElem.className = 'metric-status status-unknown';
                return;
            }}

            const total = precommit.total_hooks || 0;
            const passing = precommit.passing_hooks || 0;
            const percentage = (precommit.percentage !== undefined &&
                precommit.percentage !== null)
                ? precommit.percentage
                : (total > 0 ? (passing / total) * 100 : 0);

            valueElem.textContent = percentage.toFixed(0) + '%';
            thresholdElem.textContent = passing + '/' + total + ' Hooks';

            // Color coding per Issue #154:
            // green (100%), yellow (90-99%), red (<90%)
            let statusClass;
            let statusText;
            if (percentage >= 100) {{
                statusClass = 'status-pass';
                statusText = 'PASSING';
            }} else if (percentage >= 90) {{
                statusClass = 'status-warn';
                statusText = 'WARNING';
            }} else {{
                statusClass = 'status-fail';
                statusText = 'FAILING';
            }}
            badgeElem.textContent = statusText;
            badgeElem.className = 'metric-status ' + statusClass;
        }}

        function updateCIStatus(ci) {{
            const valueElem = document.getElementById('ci-value');
            const thresholdElem = document.getElementById('ci-threshold');
            const badgeElem = document.getElementById('ci-status-badge');

            // No-data guard (Issue #159): when there is no CI data, or the
            // status is 'unknown' (static workflow count or API failure),
            // render the gray N/A treatment BEFORE the percentage
            // thresholds so a 0% unknown card does not fall through to red
            // FAILING.
            if (!ci || ci.status === 'unknown') {{
                valueElem.textContent = 'N/A';
                thresholdElem.textContent = 'No data';
                badgeElem.textContent = 'N/A';
                badgeElem.className = 'metric-status status-unknown';
                return;
            }}

            const total = ci.total_jobs || 0;
            const passing = ci.passing_jobs || 0;
            const percentage = (ci.percentage !== undefined &&
                ci.percentage !== null)
                ? ci.percentage
                : (total > 0 ? (passing / total) * 100 : 0);

            valueElem.textContent = percentage.toFixed(0) + '%';
            thresholdElem.textContent = passing + '/' + total + ' Jobs';

            // Color coding per Issue #159:
            // green (100%), yellow (85-99%), red (<85%)
            let statusClass;
            let statusText;
            if (percentage >= 100) {{
                statusClass = 'status-pass';
                statusText = 'PASSING';
            }} else if (percentage >= 85) {{
                statusClass = 'status-warn';
                statusText = 'WARNING';
            }} else {{
                statusClass = 'status-fail';
                statusText = 'FAILING';
            }}
            badgeElem.textContent = statusText;
            badgeElem.className = 'metric-status ' + statusClass;
        }}

        function updateMetric(name, value, suffix, passing) {{
            const elem = document.getElementById(`${{name}}-value`);
            elem.textContent = value.toFixed(2) + suffix;
            updateStatus(name, passing ? 'PASSING' : 'FAILING', passing);
        }}

        function updateStatus(name, text, passing) {{
            const elem = document.getElementById(`${{name}}-status`);
            if (!elem) return;
            elem.textContent = text;
            // No-data cards pass 'N/A' (Issue #154): map to the gray
            // status-unknown state so a fresh project does not surface
            // alarming red "no data" badges.
            let statusClass;
            if (text === 'N/A') {{
                statusClass = 'status-unknown';
            }} else {{
                statusClass = passing ? 'status-pass' : 'status-fail';
            }}
            elem.className = 'metric-status ' + statusClass;
        }}

        function updatePlaceholder() {{
            // Show friendly message when metrics.json is not available
            document.getElementById('last-updated').textContent = 'No data available';
            const statusElements = document.querySelectorAll('.metric-status');
            statusElements.forEach(elem => {{
                elem.textContent = 'NO DATA';
                elem.className = 'metric-status status-warn';
            }});
        }}

        // Load metrics on page load
        document.addEventListener('DOMContentLoaded', loadMetrics);
    </script>
</body>
</html>
"""

    def _generate_ci_integration(self) -> dict[str, Any]:
        """Generate CI integration configuration snippets.

        Returns:
            Dictionary with CI integration examples for various platforms.
        """
        ci_config = {
            "github_actions": {
                "coverage_check": {
                    "name": "Coverage Check",
                    "run": f"pytest --cov --cov-fail-under="
                    f"{self.config.coverage_threshold}",
                },
                "complexity_check": {
                    "name": "Complexity Check",
                    "run": f"radon cc -n {self.config.complexity_threshold} .",
                },
                "docs_check": {
                    "name": "Documentation Check",
                    "run": "ruff check --select D .",
                },
            },
        }

        if self.config.language == "python":
            ci_config["github_actions"]["mutation_check"] = {
                "name": "Mutation Testing",
                "run": f"mutmut run --paths-to-mutate=. && "
                f"mutmut results --score-threshold={self.config.mutation_threshold}",
                "notes": "Run periodically, not on every commit",
            }

        return ci_config

    def generate(self) -> dict[str, Any]:
        """Generate complete metrics tracking configuration.

        Returns:
            Dictionary containing all generated metrics artifacts:
            - metrics_config: Core metrics configuration
            - sonarqube_config: SonarQube properties (if enabled)
            - badges: GitHub badge markdown
            - dashboard_template: HTML dashboard (if enabled)
            - ci_config: CI integration snippets

        Raises:
            ValueError: If configuration is invalid.
        """
        logger.info(
            "Generating metrics configuration for %s (%s)",
            self.config.project_name,
            self.config.language,
        )

        result = MetricsGenerationResult(
            metrics_config=self._generate_metrics_config(),
            sonarqube_config=self._generate_sonarqube_config(),
            badges=self._generate_badges(),
            dashboard_template=self._generate_dashboard_template(),
            ci_config=self._generate_ci_integration(),
        )

        logger.info(
            "Generated metrics config with %d badges and %s dashboard",
            len(result.badges),
            "enabled" if result.dashboard_template else "disabled",
        )

        return {
            "metrics_config": result.metrics_config,
            "sonarqube_config": result.sonarqube_config,
            "badges": result.badges,
            "dashboard_template": result.dashboard_template,
            "ci_config": result.ci_config,
        }

    def write_metrics_config(self, output_dir: Path) -> Path:
        """Write metrics configuration to YAML file.

        Args:
            output_dir: Directory where config file will be written.

        Returns:
            Path to written metrics.yml file.

        Raises:
            ValueError: If output_dir is a dangerous system path.
            OSError: If file cannot be written.
        """
        # Security: Validate output directory
        self._validate_output_dir(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        config_path = output_dir / "metrics.yml"

        result = self.generate()
        config_path.write_text(
            yaml.dump(result["metrics_config"], sort_keys=False), encoding="utf-8"
        )

        logger.info("Wrote metrics config to %s", config_path)
        return config_path

    def write_sonarqube_config(self, output_dir: Path) -> Path | None:
        """Write SonarQube properties file.

        Args:
            output_dir: Directory where properties file will be written.

        Returns:
            Path to sonar-project.properties, or None if not enabled.

        Raises:
            ValueError: If output_dir is a dangerous system path.
            OSError: If file cannot be written.
        """
        if not self.config.enable_sonarqube:
            return None

        # Security: Validate output directory
        self._validate_output_dir(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        sonar_path = output_dir / "sonar-project.properties"

        result = self.generate()
        if result["sonarqube_config"]:
            sonar_path.write_text(result["sonarqube_config"], encoding="utf-8")
            logger.info("Wrote SonarQube config to %s", sonar_path)
            return sonar_path

        return None

    def write_dashboard(self, output_dir: Path) -> Path | None:
        """Write dashboard HTML template.

        Args:
            output_dir: Directory where dashboard will be written.

        Returns:
            Path to dashboard.html, or None if not enabled.

        Raises:
            ValueError: If output_dir is a dangerous system path.
            OSError: If file cannot be written.
        """
        if not self.config.enable_dashboard:
            return None

        # Security: Validate output directory
        self._validate_output_dir(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        dashboard_path = output_dir / "dashboard.html"

        result = self.generate()
        if result["dashboard_template"]:
            dashboard_path.write_text(result["dashboard_template"], encoding="utf-8")
            logger.info("Wrote dashboard template to %s", dashboard_path)
            return dashboard_path

        return None

    def write_badges(self, output_dir: Path) -> Path:
        """Write badges to markdown file.

        Args:
            output_dir: Directory where badges file will be written.

        Returns:
            Path to badges.md file.

        Raises:
            ValueError: If output_dir is a dangerous system path.
            OSError: If file cannot be written.
        """
        # Security: Validate output directory
        self._validate_output_dir(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        badges_path = output_dir / "badges.md"

        result = self.generate()
        badges_content = "# Quality Badges\n\n" + "\n".join(result["badges"])
        badges_path.write_text(badges_content, encoding="utf-8")

        logger.info("Wrote %d badges to %s", len(result["badges"]), badges_path)
        return badges_path

    def write_all(self, output_dir: Path) -> dict[str, Path]:
        """Write all metrics artifacts to output directory.

        Args:
            output_dir: Root directory for all outputs.

        Returns:
            Dictionary mapping artifact names to their paths.

        Raises:
            OSError: If files cannot be written.
        """
        artifacts: dict[str, Path] = {}

        # Write metrics config
        artifacts["metrics"] = self.write_metrics_config(output_dir)

        # Write optional artifacts
        sonar_path = self.write_sonarqube_config(output_dir)
        if sonar_path:
            artifacts["sonarqube"] = sonar_path

        dashboard_path = self.write_dashboard(output_dir)
        if dashboard_path:
            artifacts["dashboard"] = dashboard_path

        if self.config.enable_badges:
            artifacts["badges"] = self.write_badges(output_dir)

        logger.info("Wrote %d metrics artifacts to %s", len(artifacts), output_dir)
        return artifacts
