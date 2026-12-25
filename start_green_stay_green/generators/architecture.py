"""Architecture enforcement generator.

Generates architecture validation configuration for import-linter (Python),
dependency-cruiser (TypeScript), go-arch-lint (Go), cargo-deny (Rust),
SwiftLint custom rules (Swift), Konsist (Kotlin), a stdlib-Python
include-boundary checker (C/C++), ArchUnit (Java), and NetArchTest (C#).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING
import warnings

from start_green_stay_green.utils.csharp import csharp_namespace
from start_green_stay_green.utils.fs import make_executable
from start_green_stay_green.utils.java import android_package
from start_green_stay_green.utils.java import android_package_path
from start_green_stay_green.utils.naming import package_identifier

if TYPE_CHECKING:
    from collections.abc import Callable

    from start_green_stay_green.ai.orchestrator import AIOrchestrator


@dataclass(frozen=True)
class ArchitectureResult:
    """Result from architecture enforcement generation.

    Attributes:
        output_dir: Directory containing generated files.
        files_created: List of files created.
        language: Target language (python, typescript, go, rust, swift,
            kotlin, cpp, java, csharp, ruby).
    """

    output_dir: Path
    files_created: list[Path]
    language: str


@dataclass(frozen=True)
class _LanguageTooling:
    """Per-language architecture tooling metadata.

    Attributes:
        tool: Human-readable name of the enforcement tool.
        config_file: Name of the generated configuration file.
        install_cmd: Shell command to install the tool.
        run_cmd: Run-command template with a ``{config_file}`` placeholder
            (e.g. ``"lint-imports --config {config_file}"``). The placeholder
            is filled with the (optionally path-prefixed) config filename at
            the call site, avoiding fragile substring replacement.
        docs_url: URL to the tool's documentation, or a local
            pointer when the tool is a generated, self-documenting
            artifact (the C/C++ checker).
        display_name: Capitalized language label for human-readable output
            (e.g. ``"Python"``, ``"TypeScript"``, ``"Go"``).
    """

    tool: str
    config_file: str
    install_cmd: str
    run_cmd: str
    docs_url: str
    display_name: str


# Maps each supported language to its architecture-enforcement tooling.
# Keeping the metadata in one place lets the README and run-script
# generators stay tool-agnostic and avoids per-language branching.
_LANGUAGE_TOOLING: dict[str, _LanguageTooling] = {
    "python": _LanguageTooling(
        tool="import-linter",
        config_file=".importlinter",
        install_cmd="pip install import-linter",
        run_cmd="lint-imports --config {config_file}",
        docs_url="https://import-linter.readthedocs.io/",
        display_name="Python",
    ),
    "typescript": _LanguageTooling(
        tool="dependency-cruiser",
        config_file=".dependency-cruiser.js",
        install_cmd="npm install -g dependency-cruiser",
        run_cmd="depcruise --config {config_file} src",
        docs_url="https://github.com/sverweij/dependency-cruiser",
        display_name="TypeScript",
    ),
    "go": _LanguageTooling(
        tool="go-arch-lint",
        config_file=".go-arch-lint.yml",
        install_cmd=("go install github.com/fe3dback/go-arch-lint@latest"),
        run_cmd="go-arch-lint check --arch-file {config_file}",
        docs_url="https://github.com/fe3dback/go-arch-lint",
        display_name="Go",
    ),
    "rust": _LanguageTooling(
        tool="cargo-deny",
        config_file="deny.toml",
        install_cmd="cargo install cargo-deny",
        # Invoke the cargo-deny binary directly (not `cargo deny`) so the
        # run script's `command -v` guard probes the actual tool rather
        # than the always-present cargo wrapper.
        run_cmd="cargo-deny check --config {config_file}",
        docs_url="https://embarkstudios.github.io/cargo-deny/",
        display_name="Rust",
    ),
    "swift": _LanguageTooling(
        # No native Swift layer linter exists (unlike import-linter or
        # go-arch-lint), so layer rules are expressed as SwiftLint custom
        # regex rules; the generated config documents that gap.
        tool="SwiftLint custom rules",
        config_file=".swiftlint-architecture.yml",
        install_cmd="brew install swiftlint",
        run_cmd="swiftlint lint --config {config_file}",
        docs_url="https://realm.github.io/SwiftLint/custom_rules.html",
        display_name="Swift",
    ),
    "kotlin": _LanguageTooling(
        # No standalone Kotlin layer linter exists either; layer rules are
        # expressed as a Konsist JUnit test over Kotlin sources. Konsist's
        # 'config' is therefore a test file compiled into the project: the
        # Gradle run command takes no config-file flag (run_cmd carries no
        # {config_file} placeholder), and the one-time wiring step — copy
        # the template into the test source set — lives in install_cmd.
        # The konsist dependency is already declared in the generated
        # app/build.gradle.kts.
        tool="Konsist",
        config_file="ArchitectureTest.kt",
        install_cmd=(
            "gradle wrapper && "
            "cp plans/architecture/ArchitectureTest.kt app/src/test/kotlin/"
        ),
        run_cmd='./gradlew testDebugUnitTest --tests "*ArchitectureTest"',
        docs_url="https://docs.konsist.lemonappdev.com/",
        display_name="Kotlin",
    ),
    "cpp": _LanguageTooling(
        # No config-driven C/C++ layer linter exists either:
        # include-what-you-use is about include hygiene (its .imp mapping
        # files cannot express layer rules) and cpp-dependencies reports
        # directory-level dependency stats without a layer-matrix config.
        # Layer rules are therefore expressed as a runnable, stdlib-only
        # Python script whose dependency matrix sits at the top of the
        # file as the editable config — the same "config the user can
        # run" shape as the Kotlin Konsist test. The generated script
        # documents its enforcement limits explicitly.
        tool="include-boundary checker (stdlib Python script)",
        config_file="check_architecture.py",
        # python3 ships on every supported dev platform and the checker
        # is stdlib-only, so there is nothing else to install.
        install_cmd="python3 --version  # stdlib-only checker, no install needed",
        run_cmd="python3 {config_file}",
        # The checker is generated and self-documenting (no external
        # tool docs exist), so the durable pointer is the artifact
        # itself rather than any remote URL that could go stale.
        docs_url="check_architecture.py (see its header comment)",
        display_name="C/C++",
    ),
    "java": _LanguageTooling(
        # ArchUnit's 'config' is a test compiled into the project, so
        # run_cmd carries no {config_file} placeholder and the one-time
        # wiring lives in install_cmd. The {package_path} placeholder is
        # resolved per-project by _resolved_install_cmd: javac requires
        # the file to sit in its package-matching directory (unlike
        # kotlinc, which tolerates the flat copy the Kotlin entry uses).
        tool="ArchUnit",
        config_file="ArchitectureTest.java",
        install_cmd=(
            "mkdir -p src/test/java/{package_path} && "
            "cp plans/architecture/ArchitectureTest.java "
            "src/test/java/{package_path}/"
        ),
        run_cmd="mvn test -Dtest=ArchitectureTest",
        docs_url="https://www.archunit.org/",
        display_name="Java",
    ),
    "csharp": _LanguageTooling(
        # NetArchTest is the issue's first choice (ArchUnitNET is the
        # alternative; it adds slices/cycle rules but a heavier API —
        # the gap is documented in the generated test). Its 'config' is
        # an xUnit test compiled into the project — the Konsist/ArchUnit
        # precedent — so run_cmd carries no {config_file} placeholder
        # and the one-time wiring lives in install_cmd. Unlike javac,
        # C# namespaces carry no directory-matching requirement, so the
        # flat copy into tests/ is correct and no {package_path}
        # resolution is needed (the inverse of the Java entry).
        tool="NetArchTest",
        config_file="ArchitectureTest.cs",
        install_cmd="cp plans/architecture/ArchitectureTest.cs tests/",
        run_cmd="dotnet test --filter FullyQualifiedName~ArchitectureTest",
        docs_url="https://github.com/BenMorris/NetArchTest",
        display_name="C#",
    ),
    "ruby": _LanguageTooling(
        # Packwerk (the issue's choice; Shopify's boundary enforcer)
        # reads packwerk.yml from the working directory — no config
        # flag exists, so run_cmd carries no {config_file} placeholder
        # and the one-time wiring (copy packwerk.yml + the root
        # package.yml to the project root) lives in install_cmd, the
        # Konsist/ArchUnit/NetArchTest parked-template precedent. The
        # gem is added in the same step: it pulls in Rails libraries that
        # a project not using it shouldn't have to install or audit. The
        # generated configs document the enforcement limits explicitly:
        # Packwerk targets Zeitwerk-style autoloaded codebases, so on
        # this plain-Ruby scaffold the check stays vacuous until
        # packages (and Zeitwerk-conventional paths) are defined.
        tool="Packwerk",
        config_file="packwerk.yml",
        install_cmd=(
            "cp plans/architecture/packwerk.yml "
            "plans/architecture/package.yml . && "
            "bundle add packwerk --group development"
        ),
        run_cmd="bundle exec packwerk check",
        docs_url="https://github.com/Shopify/packwerk",
        display_name="Ruby",
    ),
}


class ArchitectureEnforcementGenerator:
    """Generates architecture enforcement configuration.

    Generates import-linter config for Python, dependency-cruiser
    config for TypeScript, go-arch-lint config for Go, cargo-deny
    config for Rust, SwiftLint custom rules for Swift, a Konsist
    test for Kotlin, a runnable include-boundary checker for C/C++,
    an ArchUnit test for Java, a NetArchTest test for C#, and a
    Packwerk package configuration for Ruby to enforce layer
    separation and prevent circular dependencies.

    Attributes:
        orchestrator: AI orchestrator for content generation.
        output_dir: Directory for generated files.
    """

    def __init__(
        self,
        orchestrator: AIOrchestrator | None = None,
        *,
        output_dir: Path | None = None,
    ) -> None:
        """Initialize Architecture Enforcement Generator.

        Args:
            orchestrator: Deprecated. The architecture generator is fully
                deterministic; this parameter is retained for source
                compatibility and ignored. New code should omit it.
                Passing a non-``None`` value emits a
                :class:`DeprecationWarning` so callers can find the
                stale wiring before the parameter is removed in the
                Phase 3 cleanup of the optimization roadmap.
            output_dir: Output directory for generated files.
                Defaults to plans/architecture.
        """
        if orchestrator is not None:
            warnings.warn(
                "ArchitectureEnforcementGenerator's 'orchestrator' parameter "
                "is deprecated and will be removed in Phase 3 of the "
                "optimization roadmap. The generator is fully "
                "deterministic; pass nothing instead.",
                DeprecationWarning,
                stacklevel=2,
            )
        self.orchestrator = orchestrator
        self.output_dir = output_dir or Path("plans/architecture")

    def generate(
        self,
        *,
        language: str,
        project_name: str,
    ) -> ArchitectureResult:
        """Generate architecture enforcement configuration.

        Args:
            language: Target language (python, typescript, go, rust,
                swift, kotlin, cpp, java, csharp, ruby).
            project_name: Name of the project.

        Returns:
            ArchitectureResult with output directory and files created.

        Raises:
            ValueError: If language is not supported.
        """
        supported_languages = frozenset(_LANGUAGE_TOOLING)
        if language not in supported_languages:
            msg = f"Unsupported language: {language}"
            raise ValueError(msg)

        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Dispatch table keeps generate() flat as languages are added:
        # each entry is a zero-argument builder returning the config files.
        config_builders: dict[str, Callable[[], list[Path]]] = {
            "python": partial(self._generate_python_config, project_name),
            "typescript": partial(self._generate_typescript_config, project_name),
            "go": partial(self._generate_go_config, project_name),
            "rust": self._generate_rust_config,
            "swift": self._generate_swift_config,
            "kotlin": partial(self._generate_kotlin_config, project_name),
            "cpp": self._generate_cpp_config,
            "java": partial(self._generate_java_config, project_name),
            "csharp": partial(self._generate_csharp_config, project_name),
            "ruby": partial(self._generate_ruby_config, project_name),
        }
        files_created = config_builders[language]()

        # Generate README and run script
        files_created.extend(
            [
                self._generate_readme(language, project_name),
                self._generate_run_script(language, project_name),
            ]
        )

        return ArchitectureResult(
            output_dir=self.output_dir,
            files_created=files_created,
            language=language,
        )

    def _generate_python_config(self, project_name: str) -> list[Path]:
        """Generate import-linter configuration for Python.

        Args:
            project_name: Name of the project.

        Returns:
            List of files created.
        """
        importlinter_path = self.output_dir / ".importlinter"
        package_name = package_identifier(project_name)

        # Generate import-linter configuration
        config_content = f"""[importlinter]
root_package = {package_name}

[importlinter:contract:layers]
name = Enforce layered architecture
type = layers
layers =
    presentation
    application
    domain
    infrastructure

[importlinter:contract:independence]
name = Domain layer independence
type = forbidden
source_modules =
    {package_name}.domain
forbidden_modules =
    {package_name}.presentation
    {package_name}.application
    {package_name}.infrastructure

[importlinter:contract:no-cycles]
name = Prevent circular dependencies
type = independence
modules =
    {package_name}
"""

        importlinter_path.write_text(config_content, encoding="utf-8")
        return [importlinter_path]

    def _generate_typescript_config(
        self, project_name: str  # noqa: ARG002
    ) -> list[Path]:
        """Generate dependency-cruiser configuration for TypeScript.

        Args:
            project_name: Name of the project.

        Returns:
            List of files created.
        """
        dc_path = self.output_dir / ".dependency-cruiser.js"

        # Generate dependency-cruiser configuration
        config_content = """/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: 'no-circular',
      severity: 'error',
      comment: 'Circular dependencies create tight coupling and maintenance issues',
      from: {},
      to: {
        circular: true,
      },
    },
    {
      name: 'no-orphans',
      severity: 'warn',
      comment: 'Orphaned modules may indicate dead code',
      from: {
        orphan: true,
        pathNot: ['\\\\.(test|spec)\\\\.[jt]sx?$', '\\\\.(stories)\\\\.[jt]sx?$'],
      },
      to: {},
    },
    {
      name: 'enforce-layers',
      severity: 'error',
      comment: 'Enforce layered architecture: presentation -> application -> domain',
      from: {
        path: '^src/domain',
      },
      to: {
        path: '^src/(presentation|application|infrastructure)',
      },
    },
    {
      name: 'domain-independence',
      severity: 'error',
      comment: 'Domain layer should not depend on infrastructure concerns',
      from: {
        path: '^src/domain',
      },
      to: {
        path: '^src/infrastructure',
      },
    },
  ],
  options: {
    doNotFollow: {
      path: 'node_modules',
    },
    tsPreCompilationDeps: true,
    tsConfig: {
      fileName: 'tsconfig.json',
    },
    enhancedResolveOptions: {
      exportsFields: ['exports'],
      conditionNames: ['import', 'require', 'node', 'default'],
    },
    reporterOptions: {
      dot: {
        collapsePattern: 'node_modules/[^/]+',
      },
      archi: {
        collapsePattern: '^(node_modules|packages/[^/]+/src)/[^/]+',
      },
    },
  },
};
"""

        dc_path.write_text(config_content, encoding="utf-8")
        return [dc_path]

    # ARG002: project_name is unused but kept for API parity with
    # _generate_python_config / _generate_typescript_config so the
    # generate() dispatch can call every _generate_*_config uniformly.
    def _generate_go_config(self, project_name: str) -> list[Path]:  # noqa: ARG002
        """Generate go-arch-lint configuration for Go.

        go-arch-lint enforces a component map and dependency rules over Go
        packages, providing the same layer-separation and domain-independence
        guarantees as import-linter (Python) and dependency-cruiser
        (TypeScript).

        Args:
            project_name: Name of the project.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / ".go-arch-lint.yml"

        # Generate go-arch-lint configuration. Components map onto package
        # globs; the deps section forbids the domain layer from importing
        # the application, presentation, and infrastructure layers, keeping
        # business logic pure and dependency-free.
        config_content = """version: 3
workdir: .

components:
  presentation:
    in: presentation/**
  application:
    in: application/**
  domain:
    in: domain/**
  infrastructure:
    in: infrastructure/**

# Enforce layered architecture:
#   presentation -> application -> domain
# and keep the domain layer independent of outer layers.
deps:
  presentation:
    mayDependOn:
      - application
      - domain
  application:
    mayDependOn:
      - domain
  domain:
    # Domain layer must remain pure: no dependency on application,
    # presentation, or infrastructure concerns.
    mayDependOn: []
  infrastructure:
    mayDependOn:
      - domain

# domain is available to all components without an explicit deps entry.
commonComponents:
  - domain
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    # Unlike the Python config, the Rust config is project-name agnostic:
    # cargo-deny bans reference the per-layer workspace crate names, which
    # are fixed by the generated structure, so no project_name parameter
    # is needed here.
    def _generate_rust_config(self) -> list[Path]:
        """Generate cargo-deny configuration for Rust.

        cargo-deny enforces dependency rules over the Cargo crate graph.
        Layered architecture in Rust is modeled as one workspace crate per
        layer; the ``[bans]`` wrappers below restrict which crates may
        consume each layer, providing the same layer-separation and
        domain-independence guarantees as import-linter (Python),
        dependency-cruiser (TypeScript), and go-arch-lint (Go). Cycle
        prevention needs no rule at all: Cargo rejects circular crate
        dependencies at build time.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / "deny.toml"

        # Generate cargo-deny configuration. The bans section expresses the
        # layer rules: a layer crate is "banned" everywhere except inside
        # its wrapper (consumer) crates, so only outer layers may depend on
        # inner machinery. The remaining sections add dependency hygiene
        # (duplicate versions, licenses, advisories, sources).
        config_content = """\
# cargo-deny configuration enforcing layered architecture and
# dependency hygiene.
#
# Layered architecture in Rust is modeled as one workspace crate per
# layer (presentation, application, domain, infrastructure).
# Cargo itself rejects circular crate dependencies at build time, so
# no cycle rule is needed here; the bans below enforce the remaining
# layer rules: outer layers depend inward, never the reverse.

[graph]
all-features = true

[advisories]
version = 2
yanked = "deny"

[licenses]
version = 2
# Your own crate needs no license while Cargo.toml says publish = false.
private = { ignore = true }
# Allow only widely compatible licenses; extend as needed.
allow = [
    "MIT",
    "Apache-2.0",
    "Apache-2.0 WITH LLVM-exception",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "ISC",
    "Unicode-3.0",
]

[bans]
# Duplicate crate versions create the same hidden coupling and bloat
# that tangled imports do in other ecosystems. "warn" rather than
# "deny": transitive Rust dependency trees routinely contain duplicate
# semver-incompatible versions (windows-*, syn, regex families), and a
# hard deny fails on the first cargo add. Tighten to "deny" if your
# crate deliberately pins its dependency tree.
multiple-versions = "warn"
wildcards = "deny"
# Enforce layered architecture:
#   presentation -> application -> domain
# A layer crate may only be consumed by the layers listed as wrappers,
# and the domain crate (unrestricted below) must itself stay pure: it
# may not depend on application, presentation, or infrastructure.
#
# Note: cargo-deny cannot restrict what depends on the presentation
# crate without knowing the top-level binary name, so the
# domain -> presentation and application -> presentation directions
# are enforced by convention / code review rather than by this config.
deny = [
    # Only the presentation layer may drive the application layer.
    { crate = "application", wrappers = ["presentation"] },
    # Infrastructure is wired in by the outer layers, never by domain.
    { crate = "infrastructure", wrappers = ["application", "presentation"] },
]

[sources]
unknown-registry = "deny"
unknown-git = "deny"
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    # Like the Rust config, the Swift config is project-name agnostic: the
    # custom rules reference the per-layer SPM module names, which are fixed
    # by convention, so no project_name parameter is needed here.
    def _generate_swift_config(self) -> list[Path]:
        """Generate SwiftLint custom-rules configuration for Swift.

        No native Swift architecture linter exists (unlike import-linter,
        dependency-cruiser, go-arch-lint, or cargo-deny), so layer rules
        are expressed as SwiftLint custom regex rules over ``import``
        statements. The generated config documents that enforcement gap
        explicitly, mirroring how the Rust ``deny.toml`` documents what
        cargo-deny cannot restrict. The dependency matrix mirrors the Go
        config: presentation -> application -> domain, with infrastructure
        allowed to depend on domain only.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / ".swiftlint-architecture.yml"

        # Raw string: the regexes below must reach the YAML file with their
        # backslashes intact (single-quoted YAML scalars keep them literal).
        config_content = r"""# SwiftLint custom rules enforcing layered architecture.
#
# No native Swift layer linter exists (unlike import-linter for Python,
# dependency-cruiser for TypeScript, go-arch-lint for Go, or cargo-deny
# for Rust), so layer rules are expressed as SwiftLint custom regex rules
# over `import` statements.
#
# Enforcement limits (documented, not hidden):
#   - Custom rules are regex matches over source text,
#     not a resolved dependency graph. They only catch explicit `import`
#     statements of layer modules; they cannot see transitive dependencies.
#   - Layers must be modeled as separate SPM targets/modules named
#     Presentation, Application, Domain, and Infrastructure. References
#     within a single module never need an `import` and are NOT caught.
#   - No cycle rule is needed here:
#     Swift Package Manager itself rejects circular target dependencies
#     at build time.
#
# Dependency matrix (mirrors the Go go-arch-lint config):
#   presentation -> application, domain
#   application  -> domain
#   infrastructure -> domain
#   domain       -> (nothing)
#
# Run with:
#   swiftlint lint --config .swiftlint-architecture.yml

# Run only the custom architecture rules from this config so this check
# stays orthogonal to the general lint pass (.swiftlint.yml).
only_rules:
  - custom_rules

included:
  - Sources

custom_rules:
  domain_layer_purity:
    name: 'Domain layer purity'
    included: 'Sources/Domain/.*\.swift'
    regex: '^\s*(@testable\s+)?import\s+(Presentation|Application|Infrastructure)\b'
    message: 'Domain must not import Presentation, Application, or Infrastructure.'
    severity: error
  application_layer_boundary:
    name: 'Application layer boundary'
    included: 'Sources/Application/.*\.swift'
    regex: '^\s*(@testable\s+)?import\s+(Presentation|Infrastructure)\b'
    message: 'Application may only depend on Domain, never on outer layers.'
    severity: error
  infrastructure_layer_boundary:
    name: 'Infrastructure layer boundary'
    included: 'Sources/Infrastructure/.*\.swift'
    regex: '^\s*(@testable\s+)?import\s+(Presentation|Application)\b'
    message: 'Infrastructure may only depend on Domain.'
    severity: error
  presentation_layer_boundary:
    name: 'Presentation layer boundary'
    included: 'Sources/Presentation/.*\.swift'
    regex: '^\s*(@testable\s+)?import\s+Infrastructure\b'
    message: 'Presentation may depend on Application and Domain only.'
    severity: error
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    def _generate_kotlin_config(self, project_name: str) -> list[Path]:
        """Generate the Konsist architecture test for Kotlin.

        No standalone Kotlin layer linter exists (unlike import-linter,
        dependency-cruiser, go-arch-lint, or cargo-deny), so layer rules
        are expressed as a Konsist (architecture-testing library) JUnit
        test over Kotlin sources. The emitted file is a template parked in
        ``plans/architecture``: it only enforces once copied into the
        ``app/src/test/kotlin`` source set (the konsist dependency is
        already declared in the generated ``app/build.gradle.kts``). The
        test documents that wiring step and Konsist's enforcement limits
        explicitly, mirroring how the Rust ``deny.toml`` and Swift custom
        rules document their gaps. The dependency matrix mirrors the Go
        config: presentation -> application -> domain, with infrastructure
        allowed to depend on domain only.

        Args:
            project_name: Name of the project; layer packages derive from
                its sanitized Android namespace so the test stays in sync
                with the scaffolded sources.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / "ArchitectureTest.kt"

        namespace = android_package(project_name)
        config_content = f"""\
// Konsist architecture test enforcing layered architecture.
//
// No standalone Kotlin layer linter exists (unlike import-linter for
// Python, dependency-cruiser for TypeScript, go-arch-lint for Go, or
// cargo-deny for Rust), so layer rules are expressed as a Konsist
// (https://docs.konsist.lemonappdev.com/) JUnit test over Kotlin sources.
//
// Wiring (one-time): this file is a template parked in plans/architecture;
// it only enforces once it lives in a test source set. Copy it in and run:
//   cp plans/architecture/ArchitectureTest.kt app/src/test/kotlin/
//   ./gradlew testDebugUnitTest --tests "*ArchitectureTest"
// The konsist dependency is already declared in app/build.gradle.kts.
//
// Enforcement limits (documented, not hidden):
//   - Konsist analyzes Kotlin source declarations statically,
//     not a resolved dependency graph: dependencies created via
//     reflection, dependency-injection wiring, or generated/Java sources
//     are invisible to it.
//   - Layers are defined by the package convention below
//     ({namespace}.<layer>..); code outside those packages is unchecked.
//   - dependsOn checks are non-strict by default (pragmatic warn-first
//     default): a layer whose package does not exist yet passes. Tighten
//     by passing strict = true once every layer package exists.
//   - No cycle rule is needed here: Gradle itself rejects circular
//     project dependencies at build time.
//
// Dependency matrix (mirrors the Go go-arch-lint config):
//   presentation -> application, domain
//   application  -> domain
//   infrastructure -> domain
//   domain       -> (nothing)
package {namespace}.architecture

import com.lemonappdev.konsist.api.Konsist
import com.lemonappdev.konsist.api.architecture.KoArchitectureCreator.assertArchitecture
import com.lemonappdev.konsist.api.architecture.Layer
import org.junit.Test

class ArchitectureTest {{
    @Test
    fun `layers depend only inward`() {{
        Konsist
            .scopeFromProject()
            .assertArchitecture {{
                val domain = Layer("Domain", "{namespace}.domain..")
                val application = Layer("Application", "{namespace}.application..")
                val presentation = Layer("Presentation", "{namespace}.presentation..")
                val infrastructure =
                    Layer("Infrastructure", "{namespace}.infrastructure..")

                domain.dependsOnNothing()
                application.dependsOn(domain)
                presentation.dependsOn(application)
                presentation.dependsOn(domain)
                infrastructure.dependsOn(domain)
            }}
    }}
}}
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    # Like the Rust and Swift configs, the C/C++ checker is project-name
    # agnostic: layers are defined by the src/<layer> and inc/<layer>
    # directory convention, which is fixed by convention rather than
    # derived from the project name.
    def _generate_cpp_config(self) -> list[Path]:
        """Generate the include-boundary checker for C/C++.

        No config-driven C/C++ layer linter exists (unlike import-linter,
        dependency-cruiser, go-arch-lint, or cargo-deny):
        include-what-you-use targets include *hygiene* — its ``.imp``
        mapping files cannot express layer rules — and cpp-dependencies
        reports directory-level dependency statistics without a
        layer-matrix config. Layer rules are therefore expressed as a
        runnable, stdlib-only Python script whose dependency matrix sits
        at the top of the file as the editable configuration — the same
        "config the user can run" shape as the Kotlin Konsist test. The
        script documents its enforcement limits explicitly, mirroring the
        Rust ``deny.toml`` and Swift custom-rule gap notes, and runs
        warn-first (missing layer directories pass) with a documented
        ``STRICT`` tighten-me switch. The dependency matrix mirrors the
        Go config: presentation -> application -> domain, with
        infrastructure allowed to depend on domain only.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / "check_architecture.py"

        config_content = '''#!/usr/bin/env python3
"""Include-boundary architecture check for C/C++ layered projects.

Generated by Start Green Stay Green. Stdlib-only: any Python 3.10+
interpreter runs it, no install step required.

Why a script and not a tool config: no config-driven C/C++ layer linter
exists (unlike import-linter for Python, dependency-cruiser for
TypeScript, go-arch-lint for Go, or cargo-deny for Rust).
include-what-you-use targets include *hygiene* (its .imp mapping files
cannot express layer rules) and cpp-dependencies reports directory-level
dependency statistics without a layer-matrix config. This script IS the
config: edit ALLOWED_DEPENDENCIES below to change the matrix.

Enforcement limits (documented, not hidden):
  - This is a textual scan of #include directives,
    not a resolved dependency graph: transitive includes, forward
    declarations, and link-time dependencies are invisible to it.
  - Layers are defined by the src/<layer>/ and inc/<layer>/ directory
    convention; code outside those directories is unchecked, and an
    include only counts when its path starts with a layer name
    (#include "domain/clock.h"). Bare includes of sibling headers are
    NOT attributed to a layer.
  - Unlike SPM, Cargo, or Gradle, the C/C++ toolchain
    does NOT reject include cycles on its own (include guards merely
    mask them), so no cycle prevention can be attributed to the build
    system here. The layer matrix below forbids the back-edges between
    layers; intra-layer cycles remain out of scope.
  - Warn-first default: a layer directory that does not exist yet passes
    with a notice. Tighten by setting STRICT = True once every layer
    directory exists.

Dependency matrix (mirrors the Go go-arch-lint config):
  presentation -> application, domain
  application  -> domain
  infrastructure -> domain
  domain       -> (nothing)

Run from the project root (or via plans/architecture/run-check.sh):
  python3 plans/architecture/check_architecture.py
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

# --- Configuration (edit to fit your project) ---------------------------

# Which layers may include headers from which other layers.
ALLOWED_DEPENDENCIES: dict[str, frozenset[str]] = {
    "presentation": frozenset({"application", "domain"}),
    "application": frozenset({"domain"}),
    "infrastructure": frozenset({"domain"}),
    "domain": frozenset(),
}

# Directory roots scanned for the src/<layer> and inc/<layer> convention.
SOURCE_ROOTS = ("src", "inc")

SOURCE_SUFFIXES = frozenset({".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp"})

# Tighten-me: set True to fail when a layer directory is missing instead
# of passing with a notice (warn-first default while layers grow in).
STRICT = False

# -------------------------------------------------------------------------

# Matches #include "<layer>/..." and #include <<layer>/...>.
# Path-traversal includes (#include "../../other.h") are ignored by
# design: they do not name a layer, and banning them outright is a
# style decision left to clang-tidy.
_INCLUDE_RE = re.compile(r'^\\s*#\\s*include\\s+["<]([A-Za-z0-9_]+)/')


def _validate_matrix() -> list[str]:
    """Reject allowed-set entries that name no known layer (typo guard)."""
    errors: list[str] = []
    for layer, allowed in ALLOWED_DEPENDENCIES.items():
        for target in sorted(allowed):
            if target not in ALLOWED_DEPENDENCIES:
                errors.append(
                    f"ALLOWED_DEPENDENCIES['{layer}'] allows unknown "
                    f"layer '{target}' — typo?"
                )
    return errors


def _project_root() -> Path:
    """Resolve the project root whether parked or copied.

    The script ships in plans/architecture/; when run from there (or via
    run-check.sh at the project root) the project root is two levels up.
    If the user copies the script elsewhere, the working directory is
    assumed to be the project root — symlinks or exec-style invocation
    from another directory will resolve the wrong root, so run it from
    the project root in those setups.
    """
    script_dir = Path(__file__).resolve().parent
    if script_dir.name == "architecture" and script_dir.parent.name == "plans":
        return script_dir.parent.parent
    return Path.cwd()


def _layer_violations(layer_dir: Path, layer: str) -> list[str]:
    """Collect forbidden cross-layer includes inside one layer directory."""
    allowed = ALLOWED_DEPENDENCIES[layer]
    violations: list[str] = []
    for source in sorted(layer_dir.rglob("*")):
        if source.suffix not in SOURCE_SUFFIXES or not source.is_file():
            continue
        text = source.read_text(encoding="utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            match = _INCLUDE_RE.match(line)
            if match is None:
                continue
            target = match.group(1)
            if target in ALLOWED_DEPENDENCIES and target != layer:
                if target not in allowed:
                    violations.append(
                        f"{source}:{line_number}: layer '{layer}' must not "
                        f"include from layer '{target}' ({line.strip()})"
                    )
    return violations


def main() -> int:
    """Scan every layer directory and report boundary violations."""
    matrix_errors = _validate_matrix()
    if matrix_errors:
        print("Invalid ALLOWED_DEPENDENCIES matrix:")
        for error in matrix_errors:
            print(f"  {error}")
        return 2

    root = _project_root()
    violations: list[str] = []
    layers_found = 0
    for source_root in SOURCE_ROOTS:
        for layer in ALLOWED_DEPENDENCIES:
            layer_dir = root / source_root / layer
            if not layer_dir.is_dir():
                continue
            layers_found += 1
            violations.extend(_layer_violations(layer_dir, layer))

    if layers_found == 0:
        print(
            "No layer directories found under "
            f"{'/'.join(SOURCE_ROOTS)} (expected e.g. src/domain/). "
            "Passing (warn-first default; set STRICT = True to fail)."
        )
        return 1 if STRICT else 0

    if violations:
        print(f"Found {len(violations)} layer-boundary violation(s):")
        for violation in violations:
            print(f"  {violation}")
        return 1

    print(f"Architecture OK: {layers_found} layer director(y/ies) checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    def _generate_java_config(self, project_name: str) -> list[Path]:
        """Generate the ArchUnit architecture test for Java.

        ArchUnit is the canonical Java architecture-testing library
        (JUnit-based), so layer rules are expressed as an ArchUnit test
        over the compiled classes — the Java analogue of the Kotlin
        Konsist test. The emitted file is a template parked in
        ``plans/architecture``: it only enforces once copied into the
        ``src/test/java`` source set (the archunit dependency is already
        declared in the generated ``pom.xml``). The test documents that
        wiring step and ArchUnit's enforcement limits explicitly,
        mirroring the Konsist, Rust ``deny.toml``, and Swift custom-rule
        gap notes, and runs with optional layers (warn-first) plus a
        documented tighten-me switch. Unlike Gradle/Cargo, Maven does
        not reject package cycles, so an explicit slices rule enforces
        cycle freedom inside the test. The dependency matrix mirrors the
        Go config: presentation -> application -> domain, with
        infrastructure allowed to depend on domain only.

        Args:
            project_name: Name of the project; layer packages derive
                from its sanitized Android namespace so the test stays
                in sync with the scaffolded sources.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / "ArchitectureTest.java"

        namespace = android_package(project_name)
        config_content = f"""\
// ArchUnit architecture test enforcing layered architecture.
//
// ArchUnit (https://www.archunit.org/) is the canonical Java
// architecture-testing library: layer rules are expressed as a JUnit
// test over the compiled classes — the Java analogue of the Kotlin
// Konsist test.
//
// Wiring (one-time): this file is a template parked in
// plans/architecture; it only enforces once it lives in a test source
// set. javac requires the file to sit in the directory matching its
// declared package, so copy it in and run:
//   mkdir -p src/test/java/{namespace.replace(".", "/")}/architecture
//   cp plans/architecture/ArchitectureTest.java \\
//       src/test/java/{namespace.replace(".", "/")}/architecture/
//   mvn test -Dtest=ArchitectureTest
// The archunit test dependency is already declared in pom.xml.
//
// Enforcement limits (documented, not hidden):
//   - ArchUnit analyzes compiled bytecode (target/classes), so the
//     classes must compile first (mvn test does); dependencies created
//     via reflection or dependency-injection wiring are invisible, and
//     the Android app/ module sits outside the Maven build entirely.
//   - Layers are defined by the package convention below
//     ({namespace}.<layer>..); code outside those packages is
//     unchecked.
//   - withOptionalLayers(true) is the pragmatic warn-first default: a
//     layer whose package does not exist yet passes. Tighten by
//     switching to withOptionalLayers(false) once every layer package
//     exists.
//   - Unlike Gradle project graphs or Cargo crate graphs, javac and
//     Maven do NOT reject circular package dependencies, so cycle
//     prevention cannot be attributed to the build system: the slices
//     rule below enforces it inside this test.
//
// Dependency matrix (mirrors the Go go-arch-lint config):
//   presentation -> application, domain
//   application  -> domain
//   infrastructure -> domain
//   domain       -> (nothing)
package {namespace}.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.library.Architectures;
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition;
import org.junit.Test;

/** Checks the layer rules and package cycles described above. */
public class ArchitectureTest {{

  private static final String BASE_PACKAGE = "{namespace}";

  private JavaClasses projectClasses() {{
    return new ClassFileImporter().importPackages(BASE_PACKAGE);
  }}

  @Test
  public void layersDependOnlyInward() {{
    Architectures.layeredArchitecture()
        .consideringOnlyDependenciesInLayers()
        .withOptionalLayers(true)
        .layer("Domain")
        .definedBy(BASE_PACKAGE + ".domain..")
        .layer("Application")
        .definedBy(BASE_PACKAGE + ".application..")
        .layer("Presentation")
        .definedBy(BASE_PACKAGE + ".presentation..")
        .layer("Infrastructure")
        .definedBy(BASE_PACKAGE + ".infrastructure..")
        .whereLayer("Presentation")
        .mayNotBeAccessedByAnyLayer()
        .whereLayer("Application")
        .mayOnlyBeAccessedByLayers("Presentation")
        .whereLayer("Infrastructure")
        .mayNotBeAccessedByAnyLayer()
        .whereLayer("Domain")
        .mayOnlyBeAccessedByLayers("Application", "Presentation", "Infrastructure")
        .check(projectClasses());
  }}

  @Test
  public void layerPackagesAreFreeOfCycles() {{
    SlicesRuleDefinition.slices()
        .matching(BASE_PACKAGE + ".(*)..")
        .should()
        .beFreeOfCycles()
        .check(projectClasses());
  }}
}}
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    def _generate_csharp_config(self, project_name: str) -> list[Path]:
        """Generate the NetArchTest architecture test for C#.

        NetArchTest (the issue's first choice; ArchUnitNET is the
        documented alternative) expresses layer rules as an xUnit test
        over the compiled assembly — the C# analogue of the Kotlin
        Konsist and Java ArchUnit tests. The emitted file is a template
        parked in ``plans/architecture``: it only enforces once copied
        into ``tests/`` (the NetArchTest.Rules dependency is already
        declared in the generated ``.csproj``). Unlike javac, C#
        namespaces carry no directory-matching requirement, so the flat
        copy is correct — the inverse of the Java package-path lesson.
        The test documents its enforcement limits explicitly: compiled-
        assembly analysis (reflection/DI invisible), namespace-
        convention layers, the vacuous pass on still-empty layer
        namespaces (the ``withOptionalLayers(true)`` analogue, with a
        tighten-me note), and the missing slices/cycle rule (cycle
        freedom among the four layers follows from the acyclic matrix;
        ArchUnitNET is named for anything stronger). The dependency
        matrix mirrors the Go/Java configs: presentation -> application
        -> domain, with infrastructure allowed to depend on domain only.

        Args:
            project_name: Name of the project; layer namespaces derive
                from its shared PascalCase namespace so the test stays
                in sync with the scaffolded sources.

        Returns:
            List of files created.
        """
        config_path = self.output_dir / "ArchitectureTest.cs"

        namespace = csharp_namespace(project_name)
        config_content = f"""\
// NetArchTest architecture test enforcing layered architecture.
//
// NetArchTest (https://github.com/BenMorris/NetArchTest) expresses
// layer rules as an xUnit test over the compiled assembly — the C#
// analogue of the Kotlin Konsist and Java ArchUnit tests.
//
// Wiring (one-time): this file is a template parked in
// plans/architecture; it only enforces once it lives in the test
// tree. C# namespaces carry no directory-matching requirement
// (unlike Java packages), so a flat copy is correct:
//   cp plans/architecture/ArchitectureTest.cs tests/
//   dotnet test --filter FullyQualifiedName~ArchitectureTest
// The NetArchTest.Rules dependency is already declared in the
// generated .csproj.
//
// Enforcement limits (documented, not hidden):
//   - NetArchTest analyzes the compiled assembly (via Mono.Cecil), so
//     the project must build first (dotnet test does); dependencies
//     created via reflection or dependency-injection wiring are
//     invisible.
//   - Layers are defined by the namespace convention below
//     ({namespace}.<Layer>); code outside those namespaces is
//     unchecked.
//   - A rule whose namespace selects no types yet passes vacuously —
//     the pragmatic warn-first default (the ArchUnit
//     withOptionalLayers(true) analogue). Tighten by asserting
//     result.SelectedTypesForTesting is non-empty once every layer
//     namespace has code.
//   - NetArchTest has no slices/cycle rule. Cycle freedom among the
//     four layers follows from the acyclic dependency matrix below,
//     but arbitrary namespace cycles outside it go unchecked — and
//     the C# compiler does NOT reject namespace cycles, so that gap
//     cannot be attributed to the build system. ArchUnitNET
//     (https://archunitnet.readthedocs.io/) adds true cycle slices if
//     this project ever needs them.
//
// Dependency matrix (mirrors the Go/Java configs):
//   Presentation   -> Application, Domain
//   Application    -> Domain
//   Infrastructure -> Domain
//   Domain         -> (nothing)
using NetArchTest.Rules;
using Xunit;

namespace {namespace}.Architecture
{{
    public class ArchitectureTest
    {{
        private const string BaseNamespace = "{namespace}";

        private static Types ProjectTypes() =>
            Types.InAssembly(typeof(ArchitectureTest).Assembly);

        private static string Offenders(TestResult result) =>
            result.FailingTypeNames == null
                ? "(none reported)"
                : string.Join(", ", result.FailingTypeNames);

        [Fact]
        public void DomainDoesNotDependOnOuterLayers()
        {{
            var result = ProjectTypes()
                .That().ResideInNamespaceStartingWith(BaseNamespace + ".Domain")
                .ShouldNot().HaveDependencyOnAny(
                    BaseNamespace + ".Application",
                    BaseNamespace + ".Presentation",
                    BaseNamespace + ".Infrastructure")
                .GetResult();

            Assert.True(
                result.IsSuccessful,
                "Domain must stay pure; offenders: " + Offenders(result));
        }}

        [Fact]
        public void ApplicationDependsOnlyInward()
        {{
            var result = ProjectTypes()
                .That().ResideInNamespaceStartingWith(BaseNamespace + ".Application")
                .ShouldNot().HaveDependencyOnAny(
                    BaseNamespace + ".Presentation",
                    BaseNamespace + ".Infrastructure")
                .GetResult();

            Assert.True(
                result.IsSuccessful,
                "Application may depend on Domain only; offenders: "
                    + Offenders(result));
        }}

        [Fact]
        public void InfrastructureDependsOnlyOnDomain()
        {{
            var result = ProjectTypes()
                .That()
                .ResideInNamespaceStartingWith(BaseNamespace + ".Infrastructure")
                .ShouldNot().HaveDependencyOnAny(
                    BaseNamespace + ".Presentation",
                    BaseNamespace + ".Application")
                .GetResult();

            Assert.True(
                result.IsSuccessful,
                "Infrastructure may depend on Domain only; offenders: "
                    + Offenders(result));
        }}
    }}
}}
"""

        config_path.write_text(config_content, encoding="utf-8")
        return [config_path]

    def _generate_ruby_config(self, project_name: str) -> list[Path]:
        """Generate the Packwerk package configuration for Ruby.

        Packwerk (the issue's choice; Shopify's boundary enforcer)
        expresses architecture rules as packages: ``packwerk.yml``
        configures the tool and each ``package.yml`` declares a
        package and the packages it may depend on. Both files are
        parked templates in ``plans/architecture`` (the Konsist/
        ArchUnit/NetArchTest precedent): they only enforce once copied
        to the project root and the ``packwerk`` gem is added.

        The configs document their enforcement limits explicitly and
        honestly: Packwerk performs static constant-reference analysis
        and assumes Zeitwerk-style autoload paths to resolve constants
        — it is built for Rails/Zeitwerk codebases, and on this
        plain-Ruby scaffold (a single flat ``lib/``) the dependency
        check passes vacuously until packages are defined and the code
        follows Zeitwerk conventions (a tighten-me note, the
        ``withOptionalLayers(true)`` analogue). They also note WHY a
        boundary tool matters in Ruby: unlike a compiler, Ruby's
        ``require`` does NOT reject circular requires at load time — a
        require cycle silently yields a partially-defined module at
        runtime — so static boundary enforcement is the only early
        signal.

        Args:
            project_name: Name of the project (used in the generated
                file headers).

        Returns:
            List of files created.
        """
        packwerk_path = self.output_dir / "packwerk.yml"
        packwerk_content = f"""\
# Packwerk configuration for {project_name}.
#
# Generated by Start Green Stay Green (#373). This file and the root
# package.yml beside it are parked templates: copy BOTH to the project
# root to activate enforcement (plans/architecture/run-check.sh
# documents the same wiring):
#
#   cp plans/architecture/packwerk.yml plans/architecture/package.yml .
#   bundle add packwerk --group development
#   bundle exec packwerk check
#
# ENFORCEMENT LIMITS — read before relying on the gate:
#
# - Packwerk performs STATIC constant-reference analysis. Constants
#   reached via metaprogramming (const_get, send, method_missing) are
#   invisible to it.
# - Packwerk is built for Zeitwerk-style autoloaded codebases (Rails
#   apps get this for free). Constant resolution assumes
#   Zeitwerk-conventional file paths; on this plain-Ruby scaffold (a
#   single flat lib/ with explicit requires) the check passes
#   VACUOUSLY until packages are defined and the load paths follow
#   Zeitwerk conventions. Tighten as the codebase grows: split lib/
#   into package directories, give each its own package.yml with an
#   explicit dependencies list, and adopt Zeitwerk
#   (https://github.com/fxn/zeitwerk) for autoloading.
# - WHY a boundary tool at all: unlike a compiler, Ruby's require does
#   NOT reject circular requires at load time — a require cycle
#   silently yields a partially-defined module at runtime (constants
#   missing until the cycle unwinds). Packwerk's acyclic package graph
#   (validated by `bundle exec packwerk validate`) is the only EARLY
#   signal; Ruby itself will not give a load-time error.

# Patterns for folder paths to include in the analysis.
include:
  - "**/*.{{rb,rake,erb}}"

# Patterns for folder paths to exclude.
exclude:
  - "{{bin,node_modules,script,tmp,vendor}}/**/*"

# Where to find package configuration files (each package.yml defines
# one package; the root package.yml makes the whole app one package
# until you split it).
package_paths: "**/"

# Fork parsing out to subprocesses for speed.
parallel: true
"""
        packwerk_path.write_text(packwerk_content, encoding="utf-8")

        package_path = self.output_dir / "package.yml"
        package_content = f"""\
# Root package definition for {project_name} (Packwerk).
#
# Generated by Start Green Stay Green (#373). Copy to the project root
# together with packwerk.yml (see that file for the full wiring and
# enforcement-limit notes).
#
# This declares the whole application as ONE package with dependency
# enforcement switched on. With a single package there are no
# boundaries to violate yet — the gate is vacuous by construction.
# Tighten it by adding a package.yml to each component directory, e.g.:
#
#   # lib/billing/package.yml
#   enforce_dependencies: true
#   dependencies:
#     - lib/accounts
#
# After that, any constant reference that crosses a package boundary
# without a declared dependency fails `bundle exec packwerk check`,
# and `bundle exec packwerk validate` rejects cycles in the declared
# dependency graph (presentation -> application -> domain layering is
# expressed by listing only lower layers as dependencies).
enforce_dependencies: true

# Packages this package may depend on (none: it is the root).
dependencies: []
"""
        package_path.write_text(package_content, encoding="utf-8")

        return [packwerk_path, package_path]

    def _generate_readme(self, language: str, project_name: str) -> Path:
        """Generate README with usage instructions.

        Args:
            language: Target language.
            project_name: Name of the project.

        Returns:
            Path to generated README file.
        """
        readme_path = self.output_dir / "README.md"

        tooling = _LANGUAGE_TOOLING[language]
        tool = tooling.tool
        install_cmd = self._resolved_install_cmd(language, project_name)
        # Manual invocation runs from the config directory, so the bare
        # config filename is correct here (no plans/architecture/ prefix).
        run_cmd = tooling.run_cmd.format(config_file=tooling.config_file)

        readme_content = f"""# Architecture Enforcement

This directory contains architecture enforcement rules for **{project_name}**.

## Purpose

Architecture rules ensure:
- **Layer Separation**: Higher layers depend on lower layers only
- **No Circular Dependencies**: Prevent tight coupling
- **Domain Independence**: Domain logic remains pure and testable

## Tool: {tool}

### Installation

```bash
{install_cmd}
```

### Usage

Run the architecture checks:

```bash
./run-check.sh
```

Or manually:

```bash
{run_cmd}
```


## Rules Enforced

### Layer Separation

- **Presentation** → Application → Domain → Infrastructure
- Domain layer cannot depend on infrastructure or presentation
- Each layer can only depend on layers below it

### Circular Dependencies

All circular dependencies are forbidden. They create:
- Tight coupling
- Difficult testing
- Complex refactoring
- Hidden dependencies

### Domain Independence

The domain layer must remain pure:
- No framework dependencies
- No database dependencies
- No UI dependencies
- Only business logic

## Customization

Edit the configuration file:
- Python: `.importlinter`
- TypeScript: `.dependency-cruiser.js`
- Go: `.go-arch-lint.yml`
- Rust: `deny.toml`
- Swift: `.swiftlint-architecture.yml`
- Kotlin: `ArchitectureTest.kt`
- C/C++: `check_architecture.py` (the ALLOWED_DEPENDENCIES matrix at the top)
- Java: `ArchitectureTest.java` (the layered-architecture rules in the test)
- C#: `ArchitectureTest.cs` (the NetArchTest rules in the test)
- Ruby: `packwerk.yml` / `package.yml` (the Packwerk package boundaries)

See documentation:
- Python: https://import-linter.readthedocs.io/
- TypeScript: https://github.com/sverweij/dependency-cruiser
- Go: https://github.com/fe3dback/go-arch-lint
- Rust: https://embarkstudios.github.io/cargo-deny/
- Swift: https://realm.github.io/SwiftLint/custom_rules.html
- Kotlin: https://docs.konsist.lemonappdev.com/
- C/C++: the header comment in check_architecture.py (self-documented)
- Java: https://www.archunit.org/
- C#: https://github.com/BenMorris/NetArchTest
- Ruby: https://github.com/Shopify/packwerk

## Integration

Add to CI pipeline:

```yaml
- name: Check Architecture
  run: ./plans/architecture/run-check.sh
```

## References

- Clean Architecture (Robert C. Martin)
- Hexagonal Architecture (Alistair Cockburn)
- Domain-Driven Design (Eric Evans)
"""

        readme_path.write_text(readme_content, encoding="utf-8")
        return readme_path

    def _generate_run_script(self, language: str, project_name: str) -> Path:
        """Generate executable run-check.sh script.

        Args:
            language: Target language.
            project_name: Name of the project.

        Returns:
            Path to generated run script.
        """
        script_path = self.output_dir / "run-check.sh"

        script_content = self._build_run_script(language, project_name)

        script_path.write_text(script_content, encoding="utf-8")

        # Make script executable (no-op on Windows, see utils.fs #380)
        make_executable(script_path)

        return script_path

    @staticmethod
    def _resolved_install_cmd(language: str, project_name: str) -> str:
        """Resolve the install command's per-project placeholders.

        Java's install command carries a ``{package_path}`` placeholder:
        javac requires ``ArchitectureTest.java`` to live in the directory
        matching its declared package, which derives from the project
        name. Languages without the placeholder return their command
        unchanged.

        Args:
            language: Target language.
            project_name: Name of the project.

        Returns:
            The install command with any placeholders resolved.
        """
        install_cmd = _LANGUAGE_TOOLING[language].install_cmd
        if "{package_path}" not in install_cmd:
            return install_cmd
        package_path = android_package_path(project_name) + "/architecture"
        return install_cmd.replace("{package_path}", package_path)

    @staticmethod
    def _build_run_script(language: str, project_name: str) -> str:
        """Build the run-check.sh contents for a language.

        Derives the command and the binary-availability guard from the
        shared :data:`_LANGUAGE_TOOLING` metadata so adding a language
        requires no changes here.

        Args:
            language: Target language.
            project_name: Name of the project (resolves the install
                command's per-project placeholders).

        Returns:
            The shell script source for run-check.sh.
        """
        tooling = _LANGUAGE_TOOLING[language]
        install_cmd = ArchitectureEnforcementGenerator._resolved_install_cmd(
            language, project_name
        )
        # The first token of run_cmd is the binary to probe with command -v.
        binary = tooling.run_cmd.split()[0]
        # Fill the {config_file} placeholder with the path-prefixed config so
        # the script works when invoked from the project root. Using the
        # template (rather than substring replacement) keeps the substitution
        # immune to accidental collisions with other tokens in run_cmd.
        full_cmd = tooling.run_cmd.format(
            config_file=f"plans/architecture/{tooling.config_file}",
        )
        return f"""#!/usr/bin/env bash
set -euo pipefail

echo "🏛️  Checking {tooling.display_name} architecture with {tooling.tool}..."

if ! command -v {binary} &> /dev/null; then
    echo "❌ {tooling.tool} not found. Install with: {install_cmd}"
    exit 1
fi

{full_cmd}

echo "✅ Architecture checks passed!"
"""
