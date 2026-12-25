"""Unit tests for Pre-commit Generator."""

from pathlib import Path
import re
from typing import Any
from unittest.mock import Mock

import pytest
import yaml

from start_green_stay_green.generators.precommit import GenerationConfig
from start_green_stay_green.generators.precommit import LANGUAGE_CONFIGS
from start_green_stay_green.generators.precommit import PreCommitGenerator
from start_green_stay_green.generators.scripts import ScriptConfig
from start_green_stay_green.generators.scripts import ScriptsGenerator


@pytest.fixture
def mock_orchestrator() -> Mock:
    """Provide mock AIOrchestrator for testing.

    Returns:
        Mock object configured as AIOrchestrator.
    """
    return Mock()


class TestPreCommitGeneratorInitialization:
    """Test PreCommitGenerator initialization and basic instantiation."""

    def test_generator_can_be_instantiated(self, mock_orchestrator: Mock) -> None:
        """Test PreCommitGenerator can be created without arguments."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator is not None
        assert isinstance(generator, PreCommitGenerator)

    def test_generator_has_generate_method(self, mock_orchestrator: Mock) -> None:
        """Test generator has generate method."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert hasattr(generator, "generate")
        assert callable(generator.generate)

    def test_generator_has_validate_language_method(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generator has validate_language method."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert hasattr(generator, "validate_language")
        assert callable(generator.validate_language)

    def test_generator_has_get_supported_languages_method(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generator has get_supported_languages method."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert hasattr(generator, "get_supported_languages")
        assert callable(generator.get_supported_languages)

    def test_generator_has_get_language_hooks_method(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generator has get_language_hooks method."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert hasattr(generator, "get_language_hooks")
        assert callable(generator.get_language_hooks)

    def test_generator_has_count_hooks_for_language_method(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generator has count_hooks_for_language method."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert hasattr(generator, "count_hooks_for_language")
        assert callable(generator.count_hooks_for_language)


class TestGenerateWithPython:
    """Test content generation for Python projects."""

    def test_generate_python_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for Python."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert "content" in result
        assert "repos" in result
        assert "languages" in result
        assert result["content"]

    def test_generate_python_includes_header_comment(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generated Python config includes header comment."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert "# Pre-commit hooks configuration for test-project" in result["content"]

    def test_generate_python_includes_installation_instructions(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generated Python config includes installation instructions."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert "# Install: pre-commit install" in result["content"]
        assert "# Run manually: pre-commit run --all-files" in result["content"]

    def test_generate_python_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Test generated Python config is valid YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        # Remove header comments for YAML parsing
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert isinstance(parsed, dict)

    def test_generate_python_has_repos_section(self, mock_orchestrator: Mock) -> None:
        """Test generated Python config has repos section."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert "repos" in parsed
        assert isinstance(parsed["repos"], list)
        assert len(parsed["repos"]) > 0

    def test_generate_python_has_ci_configuration(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generated Python config has CI configuration."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert "ci" in parsed
        assert "autofix_commit_msg" in parsed["ci"]
        assert "autoupdate_commit_msg" in parsed["ci"]


class TestGenerateWithTypeScript:
    """Test content generation for TypeScript projects."""

    def test_generate_typescript_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for TypeScript."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="ts-project",
            language="typescript",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_typescript_includes_project_name(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generated TypeScript config includes project name."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="my-ts-app",
            language="typescript",
            language_config={},
        )
        result = generator.generate(config)
        assert "my-ts-app" in result["content"]


class TestGenerateWithGo:
    """Test content generation for Go projects."""

    def test_generate_go_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for Go."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="go-project",
            language="go",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_go_includes_golangci_lint(self, mock_orchestrator: Mock) -> None:
        """Test generated Go config includes golangci-lint."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="go-project",
            language="go",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        repos = parsed["repos"]
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("golangci-lint" in url for url in repo_urls)


class TestGenerateWithRust:
    """Test content generation for Rust projects."""

    def test_generate_rust_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for Rust."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="rust-project",
            language="rust",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_rust_includes_rustfmt(self, mock_orchestrator: Mock) -> None:
        """Test generated Rust config includes rustfmt."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="rust-project",
            language="rust",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        repos = parsed["repos"]
        # Find the rust pre-commit repo
        rust_repo = next(
            (
                repo
                for repo in repos
                if "doublify/pre-commit-rust" in repo.get("repo", "")
            ),
            None,
        )
        assert rust_repo is not None
        hooks = rust_repo.get("hooks", [])
        hook_ids = [hook.get("id", "") for hook in hooks]
        assert "fmt" in hook_ids

    def test_generate_rust_includes_clippy(self, mock_orchestrator: Mock) -> None:
        """Test generated Rust config includes clippy."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="rust-project",
            language="rust",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        repos = parsed["repos"]
        rust_repo = next(
            (
                repo
                for repo in repos
                if "doublify/pre-commit-rust" in repo.get("repo", "")
            ),
            None,
        )
        assert rust_repo is not None
        hooks = rust_repo.get("hooks", [])
        hook_ids = [hook.get("id", "") for hook in hooks]
        assert "clippy" in hook_ids


class TestGenerateWithSwift:
    """Test content generation for Swift projects."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the Swift config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="swift-project",
            language="swift",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def test_generate_swift_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for Swift."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="swift-project",
            language="swift",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_swift_content_is_valid_yaml(
        self, mock_orchestrator: Mock
    ) -> None:
        """Generated Swift pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def test_generate_swift_includes_swift_format(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generated Swift config includes a swift-format hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "swift-format" in hook_ids

    def test_generate_swift_includes_swiftlint(self, mock_orchestrator: Mock) -> None:
        """Test generated Swift config includes a SwiftLint hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "swiftlint" in hook_ids

    def test_swift_swiftlint_hook_is_strict(self, mock_orchestrator: Mock) -> None:
        """The SwiftLint hook runs with --strict so warnings fail commits."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        swiftlint = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "swiftlint"
        )
        assert "--strict" in swiftlint["entry"]

    def test_swift_local_hooks_use_system_language(
        self, mock_orchestrator: Mock
    ) -> None:
        """Local Swift hooks invoke system binaries, not SPM source builds.

        Building SwiftLint from source via pre-commit's swift language
        support takes multiple minutes on first run; the hooks must probe
        the brew/toolchain-installed binaries instead.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        for hook in local_repo["hooks"]:
            assert hook["language"] == "system", f"{hook['id']} not language: system"
            assert hook["types"] == ["swift"], f"{hook['id']} missing swift types"

    def test_generate_swift_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """Test generated Swift config includes the gitleaks secrets hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        gitleaks_repo = next(
            (repo for repo in repos if "gitleaks/gitleaks" in repo.get("repo", "")),
            None,
        )
        assert gitleaks_repo is not None
        hook_ids = [hook.get("id", "") for hook in gitleaks_repo.get("hooks", [])]
        assert "gitleaks" in hook_ids

    def test_generate_swift_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """Swift keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_swift_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """Swift keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestGenerateWithKotlin:
    """Test content generation for Kotlin projects (#357)."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the Kotlin config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="kotlin-project",
            language="kotlin",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def test_generate_kotlin_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for Kotlin."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="kotlin-project",
            language="kotlin",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_kotlin_content_is_valid_yaml(
        self, mock_orchestrator: Mock
    ) -> None:
        """Generated Kotlin pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def test_generate_kotlin_includes_ktlint(self, mock_orchestrator: Mock) -> None:
        """Test generated Kotlin config includes a ktlint hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "ktlint" in hook_ids

    def test_generate_kotlin_includes_detekt(self, mock_orchestrator: Mock) -> None:
        """Test generated Kotlin config includes a detekt hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "detekt" in hook_ids

    @pytest.mark.parametrize(
        ("hook_id", "task"), [("ktlint", "ktlintCheck"), ("detekt", "detekt")]
    )
    def test_kotlin_hooks_run_the_same_gradle_tasks_as_the_scripts(
        self, mock_orchestrator: Mock, hook_id: str, task: str
    ) -> None:
        """One Gradle task per check, so hook and script cannot differ.

        The tasks pin ktlint and detekt in build.gradle.kts. Like the
        scripts, the hooks use the wrapper when the project has one.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        hook = next(hook for hook in local_repo["hooks"] if hook.get("id") == hook_id)
        assert f"./gradlew -q {task}" in hook["entry"]
        assert f"gradle -q {task}" in hook["entry"]
        assert hook["pass_filenames"] is False

    def test_kotlin_local_hooks_use_system_language(
        self, mock_orchestrator: Mock
    ) -> None:
        """Local Kotlin hooks invoke system binaries (brew-installed CLIs).

        Neither pinterest/ktlint nor detekt/detekt ships an official
        .pre-commit-hooks.yaml manifest, so the hooks must probe the
        brew-installed binaries instead of a remote hook repo.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        for hook in local_repo["hooks"]:
            assert hook["language"] == "system", f"{hook['id']} not language: system"
            assert hook["types"] == ["kotlin"], f"{hook['id']} missing kotlin types"

    def test_generate_kotlin_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """Test generated Kotlin config includes the gitleaks secrets hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        gitleaks_repo = next(
            (repo for repo in repos if "gitleaks/gitleaks" in repo.get("repo", "")),
            None,
        )
        assert gitleaks_repo is not None
        hook_ids = [hook.get("id", "") for hook in gitleaks_repo.get("hooks", [])]
        assert "gitleaks" in hook_ids

    def test_generate_kotlin_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """Kotlin keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_kotlin_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """Kotlin keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestGenerateWithCpp:
    """Test content generation for C/C++ projects (#362)."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the cpp config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="cpp-project",
            language="cpp",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def test_generate_cpp_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for cpp."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="cpp-project",
            language="cpp",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_cpp_content_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Generated cpp pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def _local_hook(self, orchestrator: Mock, hook_id: str) -> dict[str, Any]:
        """Return one hook of the cpp config's local repo."""
        repos = self._parsed_repos(PreCommitGenerator(orchestrator))
        (hook,) = (
            hook
            for repo in repos
            if repo["repo"] == "local"
            for hook in repo["hooks"]
            if hook["id"] == hook_id
        )
        return dict(hook)

    def test_cpp_clang_tidy_skips_only_the_tizen_entry_point(
        self, mock_orchestrator: Mock
    ) -> None:
        """src/main.cpp has no compile command: it needs the Tizen SDK."""
        exclude = re.compile(
            self._local_hook(mock_orchestrator, "clang-tidy")["exclude"]
        )
        assert exclude.search("src/main.cpp")
        for checked in ("src/greeting.cpp", "tests/test_greeting.cpp", "src/main.cppx"):
            assert not exclude.search(checked), checked

    def test_cpp_cppcheck_hook_runs_the_lint_script_command(
        self, mock_orchestrator: Mock, tmp_path: Path
    ) -> None:
        """Handed headers one by one, cppcheck would parse them as C."""
        hook = self._local_hook(mock_orchestrator, "cppcheck")
        assert hook["pass_filenames"] is False
        config = ScriptConfig(language="cpp", package_name="demo")
        scripts = ScriptsGenerator(tmp_path, config, project_root=tmp_path).generate()
        lint = " ".join(scripts["lint.sh"].read_text().replace("\\\n", " ").split())
        assert hook["entry"] in lint
        assert hook["entry"].endswith("-I inc src tests")

    def test_generate_cpp_includes_clang_format_mirror(
        self, mock_orchestrator: Mock
    ) -> None:
        """clang-format runs from its official pre-commit mirror.

        pre-commit/mirrors-clang-format installs a pinned clang-format
        wheel from PyPI, so the format hook works without a local LLVM
        install — unlike clang-tidy/cppcheck, which have no official
        mirror and must run as local system hooks.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        mirror_repo = next(
            (repo for repo in repos if "mirrors-clang-format" in repo.get("repo", "")),
            None,
        )
        assert mirror_repo is not None
        hook_ids = [hook.get("id", "") for hook in mirror_repo.get("hooks", [])]
        assert "clang-format" in hook_ids

    def test_cpp_clang_format_hook_scopes_to_c_and_cpp(
        self, mock_orchestrator: Mock
    ) -> None:
        """The mirror hook is narrowed from its broad default file set."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        mirror_repo = next(
            repo for repo in repos if "mirrors-clang-format" in repo.get("repo", "")
        )
        clang_format = mirror_repo["hooks"][0]
        assert clang_format["types_or"] == ["c", "c++"]

    def test_generate_cpp_includes_clang_tidy(self, mock_orchestrator: Mock) -> None:
        """Test generated cpp config includes a clang-tidy hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "clang-tidy" in hook_ids

    def test_generate_cpp_includes_cppcheck(self, mock_orchestrator: Mock) -> None:
        """Test generated cpp config includes a cppcheck hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "cppcheck" in hook_ids

    def test_cpp_clang_tidy_hook_uses_compile_commands(
        self, mock_orchestrator: Mock
    ) -> None:
        """The clang-tidy hook reads the exported compile database.

        -p build resolves build/compile_commands.json, which the
        generated CMakeLists.txt exports (CMAKE_EXPORT_COMPILE_COMMANDS),
        so the hook and lint.sh analyze with identical flags.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        clang_tidy = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "clang-tidy"
        )
        assert "-p build" in clang_tidy["entry"]
        assert clang_tidy["types"] == ["c++"]

    def test_cpp_cppcheck_hook_fails_on_findings(self, mock_orchestrator: Mock) -> None:
        """cppcheck must exit non-zero on findings to gate the commit."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        cppcheck = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "cppcheck"
        )
        assert "--error-exitcode=1" in cppcheck["entry"]
        assert cppcheck["types_or"] == ["c", "c++"]

    def test_cpp_local_hooks_use_system_language(self, mock_orchestrator: Mock) -> None:
        """Local cpp hooks invoke system binaries (brew/apt-installed CLIs).

        Neither clang-tidy nor cppcheck ships an official
        .pre-commit-hooks.yaml manifest, so the hooks must probe the
        installed binaries instead of a remote hook repo.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        for hook in local_repo["hooks"]:
            assert hook["language"] == "system", f"{hook['id']} not language: system"

    def test_generate_cpp_includes_check_xml(self, mock_orchestrator: Mock) -> None:
        """tizen-manifest.xml well-formedness is gated via check-xml."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        standard_repo = next(
            repo for repo in repos if "pre-commit-hooks" in repo.get("repo", "")
        )
        hook_ids = [hook.get("id", "") for hook in standard_repo.get("hooks", [])]
        assert "check-xml" in hook_ids

    def test_generate_cpp_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """Test generated cpp config includes the gitleaks secrets hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        gitleaks_repo = next(
            (repo for repo in repos if "gitleaks/gitleaks" in repo.get("repo", "")),
            None,
        )
        assert gitleaks_repo is not None
        hook_ids = [hook.get("id", "") for hook in gitleaks_repo.get("hooks", [])]
        assert "gitleaks" in hook_ids

    def test_generate_cpp_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """cpp keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_cpp_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """cpp keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestGenerateWithJava:
    """Test content generation for Java projects (#367)."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the java config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="java-project",
            language="java",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def test_generate_java_returns_dict(self, mock_orchestrator: Mock) -> None:
        """Test generate returns dict for java."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="java-project",
            language="java",
            language_config={},
        )
        result = generator.generate(config)
        assert isinstance(result, dict)
        assert result["content"]

    def test_generate_java_content_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Generated java pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def test_generate_java_includes_google_java_format(
        self, mock_orchestrator: Mock
    ) -> None:
        """google-java-format runs as a local system hook.

        Unlike clang-format, google-java-format has no official
        pre-commit mirror (the only hook repos are unofficial wrappers
        that download release jars at runtime), so the formatter probes
        the installed binary — the Swift/Kotlin precedent.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(
            (repo for repo in repos if repo.get("repo") == "local"),
            None,
        )
        assert local_repo is not None
        hook_ids = [hook.get("id", "") for hook in local_repo.get("hooks", [])]
        assert "google-java-format" in hook_ids

    def test_java_formatter_hook_is_the_same_command_as_format_sh(
        self, mock_orchestrator: Mock
    ) -> None:
        """The hook checks with Spotless, whose version the pom pins.

        ``spotless:apply`` exits 0 whether or not it changed anything,
        so it could never fail a commit (scripts/format.sh --fix keeps
        the fixing path).
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        entries = [hook["entry"] for hook in local_repo["hooks"]]
        assert "mvn -q spotless:check" in entries
        assert not any("spotless:apply" in entry for entry in entries)

    @pytest.mark.parametrize("hook_id", ["checkstyle", "pmd", "spotbugs"])
    def test_generate_java_includes_maven_goal_linters(
        self, mock_orchestrator: Mock, hook_id: str
    ) -> None:
        """Checkstyle/PMD/SpotBugs run as Maven goals the pom resolves.

        The #366 pom already pins and configures all three plugins, so
        the hooks invoke `mvn -q <prefix>:check` — slower than native
        binaries but zero-install and impossible to version-drift from
        the build (single source of tool truth: pom.xml).
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        hook = next(
            (h for h in local_repo["hooks"] if h.get("id") == hook_id),
            None,
        )
        assert hook is not None, f"missing {hook_id} hook"
        assert hook["entry"].startswith("mvn -q ")
        assert f"{hook_id}:check" in hook["entry"]
        assert hook["pass_filenames"] is False
        assert hook["types"] == ["java"]

    def test_java_spotbugs_hook_compiles_first(self, mock_orchestrator: Mock) -> None:
        """The SpotBugs hook compiles before analyzing.

        SpotBugs reads bytecode and `mvn spotbugs:check` silently skips
        when target/classes is empty, so the entry must run the compile
        phase first or the gate is a no-op.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        spotbugs = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "spotbugs"
        )
        assert "compile" in spotbugs["entry"]
        assert spotbugs["entry"].index("compile") < spotbugs["entry"].index(
            "spotbugs:check"
        )

    def test_java_local_hooks_use_system_language(
        self, mock_orchestrator: Mock
    ) -> None:
        """Local java hooks invoke system binaries (mvn / brew CLIs)."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        local_repo = next(repo for repo in repos if repo.get("repo") == "local")
        for hook in local_repo["hooks"]:
            assert hook["language"] == "system", f"{hook['id']} not language: system"
            assert hook["types"] == ["java"], f"{hook['id']} missing java types"

    def test_generate_java_includes_check_xml(self, mock_orchestrator: Mock) -> None:
        """AndroidManifest.xml/layout XML well-formedness is gated via check-xml."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        standard_repo = next(
            repo for repo in repos if "pre-commit-hooks" in repo.get("repo", "")
        )
        hook_ids = [hook.get("id", "") for hook in standard_repo.get("hooks", [])]
        assert "check-xml" in hook_ids

    def test_generate_java_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """Test generated java config includes the gitleaks secrets hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        gitleaks_repo = next(
            (repo for repo in repos if "gitleaks/gitleaks" in repo.get("repo", "")),
            None,
        )
        assert gitleaks_repo is not None
        hook_ids = [hook.get("id", "") for hook in gitleaks_repo.get("hooks", [])]
        assert "gitleaks" in hook_ids

    def test_generate_java_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """java keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_java_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """java keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestGenerateWithCsharp:
    """Test content generation for C# projects (#370)."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the csharp config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="csharp-project",
            language="csharp",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def _local_repo(self, generator: PreCommitGenerator) -> dict[str, Any]:
        """Return the ``repo: local`` block from the csharp config."""
        repos = self._parsed_repos(generator)
        return next(repo for repo in repos if repo.get("repo") == "local")

    def test_generate_csharp_content_is_valid_yaml(
        self, mock_orchestrator: Mock
    ) -> None:
        """Generated csharp pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def test_csharp_dotnet_format_hook_fails_on_unformatted(
        self, mock_orchestrator: Mock
    ) -> None:
        """The formatter hook is check-mode and fails on unformatted files.

        A bare ``dotnet format`` rewrites files and exits 0 either way,
        so it could never fail a commit; the hook must use
        ``--verify-no-changes``, which exits non-zero when formatting
        is needed (scripts/format.sh keeps the fixing path).
        """
        generator = PreCommitGenerator(mock_orchestrator)
        local_repo = self._local_repo(generator)
        formatter = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "dotnet-format"
        )
        assert "--verify-no-changes" in formatter["entry"]
        assert formatter["entry"].startswith("dotnet format")

    def test_csharp_roslyn_hook_builds_with_manifest_owned_gate(
        self, mock_orchestrator: Mock
    ) -> None:
        """The lint hook is a plain build; the csproj owns the policy.

        Roslyn analyzers (SDK rules, CA1502 complexity, SecurityCodeScan)
        all run inside the compiler, and the generated csproj sets
        TreatWarningsAsErrors — so `dotnet build` IS the failing lint
        gate and the hook must not restate any -warnaserror flag
        (single home: the csproj).
        """
        generator = PreCommitGenerator(mock_orchestrator)
        local_repo = self._local_repo(generator)
        linter = next(
            hook for hook in local_repo["hooks"] if hook.get("id") == "roslyn-analyzers"
        )
        assert linter["entry"].startswith("dotnet build")
        assert "warnaserror" not in linter["entry"]

    def test_csharp_local_hooks_run_once_per_commit(
        self, mock_orchestrator: Mock
    ) -> None:
        """dotnet hooks operate on the project, not on filenames.

        ``dotnet format`` and ``dotnet build`` take a project (not a
        file list), so the hooks must set ``pass_filenames: false`` and
        scope themselves to C# sources via types — otherwise pre-commit
        would append staged paths as misparsed CLI arguments.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        local_repo = self._local_repo(generator)
        for hook in local_repo["hooks"]:
            assert hook["pass_filenames"] is False, f"{hook['id']} passes filenames"
            assert hook["language"] == "system", f"{hook['id']} not language: system"
            assert hook["types"] == ["c#"], f"{hook['id']} missing c# types"

    def test_generate_csharp_includes_check_xml(self, mock_orchestrator: Mock) -> None:
        """The csproj manifest's XML well-formedness is gated via check-xml.

        identify tags ``.csproj`` files as xml, so the stock check-xml
        hook covers the manifest (the AndroidManifest/tizen-manifest
        precedent) without a files override.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        standard_repo = next(
            repo for repo in repos if "pre-commit-hooks" in repo.get("repo", "")
        )
        hook_ids = [hook.get("id", "") for hook in standard_repo.get("hooks", [])]
        assert "check-xml" in hook_ids

    def test_generate_csharp_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """Test generated csharp config includes the gitleaks secrets hook."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        gitleaks_repo = next(
            (repo for repo in repos if "gitleaks/gitleaks" in repo.get("repo", "")),
            None,
        )
        assert gitleaks_repo is not None
        hook_ids = [hook.get("id", "") for hook in gitleaks_repo.get("hooks", [])]
        assert "gitleaks" in hook_ids

    def test_generate_csharp_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """csharp keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_csharp_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """csharp keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestGenerateWithRuby:
    """Test content generation for Ruby projects (#373)."""

    @staticmethod
    def _parsed_repos(generator: PreCommitGenerator) -> list[dict[str, Any]]:
        """Generate the ruby config and return its parsed repos list."""
        config = GenerationConfig(
            project_name="ruby-project",
            language="ruby",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        return list(parsed["repos"])

    def _rubocop_repo(self, generator: PreCommitGenerator) -> dict[str, Any]:
        """Return the rubocop repo block from the ruby config."""
        repos = self._parsed_repos(generator)
        return next(repo for repo in repos if "rubocop/rubocop" in repo.get("repo", ""))

    def test_generate_ruby_content_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Generated ruby pre-commit config must be parseable YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        assert isinstance(repos, list)
        assert repos

    def test_generate_ruby_includes_gitleaks(self, mock_orchestrator: Mock) -> None:
        """ruby keeps the gitleaks hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("gitleaks" in url for url in repo_urls)

    def test_generate_ruby_includes_detect_secrets(
        self, mock_orchestrator: Mock
    ) -> None:
        """ruby keeps the detect-secrets hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("Yelp/detect-secrets" in url for url in repo_urls)

    def test_generate_ruby_includes_shellcheck(self, mock_orchestrator: Mock) -> None:
        """ruby keeps the shellcheck hook shared by every language."""
        generator = PreCommitGenerator(mock_orchestrator)
        repos = self._parsed_repos(generator)
        repo_urls = [repo.get("repo", "") for repo in repos]
        assert any("shellcheck-py" in url for url in repo_urls)


class TestValidateLanguage:
    """Test language validation functionality."""

    def test_validate_language_python_returns_true(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns True for Python."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("python")

    def test_validate_language_typescript_returns_true(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns True for TypeScript."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("typescript")

    def test_validate_language_go_returns_true(self, mock_orchestrator: Mock) -> None:
        """Test validate_language returns True for Go."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("go")

    def test_validate_language_swift_returns_true(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns True for Swift."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("swift")

    def test_validate_language_kotlin_returns_true(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns True for Kotlin."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("kotlin")

    def test_validate_language_cpp_returns_true(self, mock_orchestrator: Mock) -> None:
        """Test validate_language returns True for cpp."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("cpp")

    def test_validate_language_java_returns_true(self, mock_orchestrator: Mock) -> None:
        """Test validate_language returns True for java (#367)."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("java")

    def test_validate_language_rust_returns_true(self, mock_orchestrator: Mock) -> None:
        """Test validate_language returns True for Rust."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("rust")

    def test_validate_language_unsupported_returns_false(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns False for unsupported language."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert not generator.validate_language("cobol")

    def test_validate_language_empty_string_returns_false(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test validate_language returns False for empty string."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert not generator.validate_language("")

    def test_validate_language_case_sensitive(self, mock_orchestrator: Mock) -> None:
        """Test validate_language is case sensitive."""
        generator = PreCommitGenerator(mock_orchestrator)
        assert not generator.validate_language("Python")
        assert not generator.validate_language("PYTHON")


class TestGetSupportedLanguages:
    """Test getting list of supported languages."""

    def test_get_supported_languages_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages returns list."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert isinstance(result, list)

    def test_get_supported_languages_includes_python(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes python."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "python" in result

    def test_get_supported_languages_includes_typescript(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes typescript."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "typescript" in result

    def test_get_supported_languages_includes_go(self, mock_orchestrator: Mock) -> None:
        """Test get_supported_languages includes go."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "go" in result

    def test_get_supported_languages_includes_rust(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes rust."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "rust" in result

    def test_get_supported_languages_includes_swift(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes swift."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "swift" in result

    def test_get_supported_languages_includes_kotlin(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes kotlin."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "kotlin" in result

    def test_get_supported_languages_includes_cpp(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes cpp."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "cpp" in result

    def test_get_supported_languages_includes_java(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes java (#367)."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "java" in result

    def test_get_supported_languages_includes_csharp(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages includes csharp (#370)."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert "csharp" in result

    def test_get_supported_languages_exact_count(self, mock_orchestrator: Mock) -> None:
        """get_supported_languages count is exact (ruby joined with #373)."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert len(result) == 10

    def test_get_supported_languages_no_duplicates(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_supported_languages has no duplicates."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_supported_languages()
        assert len(result) == len(set(result))


class TestGetLanguageHooks:
    """Test getting hooks for specific language."""

    def test_get_language_hooks_python_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for python."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("python")
        assert isinstance(result, list)

    def test_get_language_hooks_python_not_empty(self, mock_orchestrator: Mock) -> None:
        """Test get_language_hooks returns non-empty list for python."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("python")
        assert result

    def test_get_language_hooks_typescript_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for typescript."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("typescript")
        assert isinstance(result, list)

    def test_get_language_hooks_go_returns_list(self, mock_orchestrator: Mock) -> None:
        """Test get_language_hooks returns list for go."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("go")
        assert isinstance(result, list)

    def test_get_language_hooks_rust_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for rust."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("rust")
        assert isinstance(result, list)

    def test_get_language_hooks_swift_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for swift."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("swift")
        assert isinstance(result, list)

    def test_get_language_hooks_kotlin_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for kotlin."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("kotlin")
        assert isinstance(result, list)

    def test_get_language_hooks_cpp_returns_list(self, mock_orchestrator: Mock) -> None:
        """Test get_language_hooks returns list for cpp."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("cpp")
        assert isinstance(result, list)

    def test_get_language_hooks_java_returns_list(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks returns list for java (#367)."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("java")
        assert isinstance(result, list)

    def test_get_language_hooks_unsupported_raises_error(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test get_language_hooks raises ValueError for unsupported language."""
        generator = PreCommitGenerator(mock_orchestrator)
        with pytest.raises(ValueError, match="Unsupported language"):
            generator.get_language_hooks("cobol")

    def test_get_language_hooks_python_has_repo_structure(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test Python hooks have proper repo structure."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.get_language_hooks("python")
        for repo in result:
            assert "repo" in repo or "id" in repo
            assert "hooks" in repo


class TestCountHooksForLanguage:
    """Test counting hooks for specific language."""

    def test_count_hooks_python_returns_int(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language returns int for python."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("python")
        assert isinstance(result, int)

    def test_count_hooks_python_greater_than_zero(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test count_hooks_for_language returns positive int for python."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("python")
        assert result > 0

    def test_count_hooks_python_greater_than_twenty(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test Python has many hooks configured."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("python")
        assert result >= 20

    def test_count_hooks_typescript_returns_int(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language returns int for typescript."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("typescript")
        assert isinstance(result, int)

    def test_count_hooks_go_returns_int(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language returns int for go."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("go")
        assert isinstance(result, int)

    def test_count_hooks_rust_returns_int(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language returns int for rust."""
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("rust")
        assert isinstance(result, int)

    def test_count_hooks_swift_counts_every_hook(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language sums all Swift hooks exactly.

        12 shared pre-commit-hooks + swift-format + swiftlint + gitleaks
        + shellcheck + detect-secrets = 17.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("swift")
        assert result == 17

    def test_count_hooks_kotlin_counts_every_hook(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test count_hooks_for_language sums all Kotlin hooks exactly.

        12 shared pre-commit-hooks + ktlint + detekt + gitleaks
        + shellcheck + detect-secrets = 17.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("kotlin")
        assert result == 17

    def test_count_hooks_cpp_counts_every_hook(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language sums all cpp hooks exactly.

        13 shared pre-commit-hooks (12 + check-xml for tizen-manifest.xml)
        + clang-format + clang-tidy + cppcheck + gitleaks + shellcheck
        + detect-secrets = 19.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        result = generator.count_hooks_for_language("cpp")
        assert result == 19

    def test_count_hooks_unsupported_raises_error(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test count_hooks_for_language raises ValueError for unsupported language."""
        generator = PreCommitGenerator(mock_orchestrator)
        with pytest.raises(ValueError, match="Unsupported language"):
            generator.count_hooks_for_language("cobol")

    def test_count_hooks_python_less_than_typescript(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test Python typically has more hooks than TypeScript."""
        generator = PreCommitGenerator(mock_orchestrator)
        python_count = generator.count_hooks_for_language("python")
        typescript_count = generator.count_hooks_for_language("typescript")
        assert python_count > typescript_count


class TestGenerateWithUnsupportedLanguage:
    """Test handling of unsupported languages."""

    def test_generate_unsupported_language_raises_error(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generate raises ValueError for unsupported language."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="cobol",
            language_config={},
        )
        with pytest.raises(ValueError, match="Unsupported language"):
            generator.generate(config)

    def test_generate_unsupported_language_mentions_supported(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test error message mentions supported languages."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="unsupported",
            language_config={},
        )
        with pytest.raises(ValueError, match="Supported languages"):
            generator.generate(config)

    def test_generate_empty_language_raises_error(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generate raises ValueError for empty language."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="",
            language_config={},
        )
        with pytest.raises(ValueError, match="language"):
            generator.generate(config)


class TestLanguageConfigsStructure:
    """Test LANGUAGE_CONFIGS data structure."""

    def test_language_configs_is_dict(self) -> None:
        """Test LANGUAGE_CONFIGS is a dictionary."""
        assert isinstance(LANGUAGE_CONFIGS, dict)

    def test_language_configs_not_empty(self) -> None:
        """Test LANGUAGE_CONFIGS is not empty."""
        assert LANGUAGE_CONFIGS

    def test_language_configs_has_python(self) -> None:
        """Test LANGUAGE_CONFIGS has python entry."""
        assert "python" in LANGUAGE_CONFIGS

    def test_language_configs_has_typescript(self) -> None:
        """Test LANGUAGE_CONFIGS has typescript entry."""
        assert "typescript" in LANGUAGE_CONFIGS

    def test_language_configs_has_go(self) -> None:
        """Test LANGUAGE_CONFIGS has go entry."""
        assert "go" in LANGUAGE_CONFIGS

    def test_language_configs_has_rust(self) -> None:
        """Test LANGUAGE_CONFIGS has rust entry."""
        assert "rust" in LANGUAGE_CONFIGS

    def test_language_configs_has_swift(self) -> None:
        """Test LANGUAGE_CONFIGS has swift entry."""
        assert "swift" in LANGUAGE_CONFIGS

    def test_language_configs_has_kotlin(self) -> None:
        """Test LANGUAGE_CONFIGS has kotlin entry."""
        assert "kotlin" in LANGUAGE_CONFIGS

    def test_language_configs_has_cpp(self) -> None:
        """Test LANGUAGE_CONFIGS has cpp entry."""
        assert "cpp" in LANGUAGE_CONFIGS

    def test_each_language_has_hooks_key(self) -> None:
        """Test each language config has hooks key."""
        for language, config in LANGUAGE_CONFIGS.items():
            assert "hooks" in config, f"{language} missing 'hooks' key"

    def test_each_language_has_default_language_version(self) -> None:
        """Test each language config has default_language_version key."""
        for language, config in LANGUAGE_CONFIGS.items():
            assert (
                "default_language_version" in config
            ), f"{language} missing 'default_language_version' key"

    def test_hooks_are_list(self) -> None:
        """Test hooks in each language are lists."""
        for language, config in LANGUAGE_CONFIGS.items():
            assert isinstance(config["hooks"], list), f"{language} hooks not a list"

    def test_default_language_version_is_dict(self) -> None:
        """Test default_language_version in each language is dict."""
        for language, config in LANGUAGE_CONFIGS.items():
            assert isinstance(
                config["default_language_version"], dict
            ), f"{language} default_language_version not a dict"


class TestEdgeCases:
    """Test edge cases and special scenarios."""

    def test_generate_with_special_characters_in_project_name(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generate handles special characters in project name."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="my-test-project_v2.0",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert "my-test-project_v2.0" in result["content"]

    def test_generate_with_unicode_in_project_name(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generate handles unicode in project name."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="projet-fr",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert "projet-fr" in result["content"]

    def test_generate_with_long_project_name(self, mock_orchestrator: Mock) -> None:
        """Test generate handles long project name."""
        generator = PreCommitGenerator(mock_orchestrator)
        long_name = "a" * 100
        config = GenerationConfig(
            project_name=long_name,
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert long_name in result["content"]

    def test_generate_idempotent(self, mock_orchestrator: Mock) -> None:
        """Test generate produces same output when called multiple times."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test-project",
            language="python",
            language_config={},
        )
        result1 = generator.generate(config)
        result2 = generator.generate(config)
        assert result1["content"] == result2["content"]

    def test_multiple_generators_independent(self, mock_orchestrator: Mock) -> None:
        """Test multiple generator instances are independent."""
        gen1 = PreCommitGenerator(mock_orchestrator)
        gen2 = PreCommitGenerator(mock_orchestrator)

        config1 = GenerationConfig(
            project_name="project1",
            language="python",
            language_config={},
        )
        config2 = GenerationConfig(
            project_name="project2",
            language="typescript",
            language_config={},
        )

        result1 = gen1.generate(config1)
        result2 = gen2.generate(config2)

        assert "project1" in result1["content"]
        assert "project2" in result2["content"]
        assert "project1" not in result2["content"]


class TestYAMLValidation:
    """Test YAML output validation for all languages."""

    def test_python_output_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Test Python output can be parsed as YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert parsed is not None

    def test_typescript_output_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Test TypeScript output can be parsed as YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="typescript",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert parsed is not None

    def test_go_output_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Test Go output can be parsed as YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="go",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert parsed is not None

    def test_rust_output_is_valid_yaml(self, mock_orchestrator: Mock) -> None:
        """Test Rust output can be parsed as YAML."""
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="rust",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)
        assert parsed is not None


class TestGenerationConfigCreation:
    """Test GenerationConfig dataclass."""

    def test_generation_config_creation(self) -> None:
        """Test creating GenerationConfig instance."""
        config = GenerationConfig(
            project_name="test",
            language="python",
            language_config={},
        )
        assert config.project_name == "test"
        assert config.language == "python"
        assert not config.language_config

    def test_generation_config_with_language_config(self) -> None:
        """Test GenerationConfig with language config dict."""
        lang_config = {"key": "value"}
        config = GenerationConfig(
            project_name="test",
            language="python",
            language_config=lang_config,
        )
        assert config.language_config == lang_config


class TestMutationKillers:
    """Targeted tests to kill mutations and achieve high mutation score."""

    def test_validate_language_exact_comparison(self, mock_orchestrator: Mock) -> None:
        """Test validate_language uses exact comparison.

        Kills mutations: in → not in
        """
        generator = PreCommitGenerator(mock_orchestrator)
        assert generator.validate_language("python")
        assert not generator.validate_language("unknown")

    def test_count_hooks_increments_correctly(self, mock_orchestrator: Mock) -> None:
        """Test count_hooks_for_language increments by exact count.

        Kills mutations: += 1 → += 0, += 2
        """
        generator = PreCommitGenerator(mock_orchestrator)
        python_count = generator.count_hooks_for_language("python")
        hooks = generator.get_language_hooks("python")
        total = sum(len(repo.get("hooks", [])) for repo in hooks)
        assert python_count == total

    def test_generate_includes_all_required_sections(
        self, mock_orchestrator: Mock
    ) -> None:
        """Test generate includes all required YAML sections.

        Kills mutations that remove sections.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        yaml_content = "\n".join(
            line for line in result["content"].split("\n") if not line.startswith("#")
        )
        parsed = yaml.safe_load(yaml_content)

        # Verify all sections exist
        assert "default_language_version" in parsed
        assert "repos" in parsed
        assert "ci" in parsed

    def test_error_message_exact_text(self, mock_orchestrator: Mock) -> None:
        """Test error message contains exact text.

        Kills mutations in error message strings.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="test",
            language="invalid",
            language_config={},
        )
        with pytest.raises(ValueError, match=r"Unsupported language.*invalid"):
            generator.generate(config)

    def test_header_comment_format(self, mock_orchestrator: Mock) -> None:
        """Test header comment has exact format.

        Kills mutations in string formatting.
        """
        generator = PreCommitGenerator(mock_orchestrator)
        config = GenerationConfig(
            project_name="my-project",
            language="python",
            language_config={},
        )
        result = generator.generate(config)
        assert result["content"].startswith(
            "# Pre-commit hooks configuration for my-project\n"
        )

    def test_language_config_typescript_exact_hooks_count(self) -> None:
        """Test TypeScript has exact expected hook count."""
        ts_hooks = LANGUAGE_CONFIGS["typescript"]["hooks"]
        assert len(ts_hooks) == 4

    def test_language_config_go_exact_hooks_count(self) -> None:
        """Test Go has exact expected hook count."""
        go_hooks = LANGUAGE_CONFIGS["go"]["hooks"]
        assert len(go_hooks) == 4

    def test_language_config_rust_exact_hooks_count(self) -> None:
        """Test Rust has exact expected hook count."""
        rust_hooks = LANGUAGE_CONFIGS["rust"]["hooks"]
        assert len(rust_hooks) == 4

    # Python Configuration - Exact URL and Version Tests
    def test_python_pre_commit_hooks_repo_url_exact(self) -> None:
        """Test Python pre-commit-hooks repo URL is exact."""
        repo = LANGUAGE_CONFIGS["python"]["hooks"][0]
        assert repo["repo"] == "https://github.com/pre-commit/pre-commit-hooks"

    # Python Hook IDs - Exact Tests
    def test_python_trailing_whitespace_id_exact(self) -> None:
        """Test trailing-whitespace hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[0]["id"] == "trailing-whitespace"

    def test_python_end_of_file_fixer_id_exact(self) -> None:
        """Test end-of-file-fixer hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[1]["id"] == "end-of-file-fixer"

    def test_python_check_yaml_id_exact(self) -> None:
        """Test check-yaml hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[2]["id"] == "check-yaml"

    def test_python_detect_private_key_id_exact(self) -> None:
        """Test detect-private-key hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[12]["id"] == "detect-private-key"

    def test_python_fix_byte_order_marker_id_exact(self) -> None:
        """Test fix-byte-order-marker hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[13]["id"] == "fix-byte-order-marker"

    def test_python_mixed_line_ending_id_exact(self) -> None:
        """Test mixed-line-ending hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[14]["id"] == "mixed-line-ending"

    def test_python_mixed_line_ending_args_exact(self) -> None:
        """Test mixed-line-ending args are exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[14]["args"] == ["--fix=lf"]

    def test_python_no_commit_to_branch_id_exact(self) -> None:
        """Test no-commit-to-branch hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[15]["id"] == "no-commit-to-branch"

    def test_python_no_commit_to_branch_args_exact(self) -> None:
        """Test no-commit-to-branch args are exact."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][0]["hooks"]
        assert hooks[15]["args"] == ["--branch", "main"]

    def test_python_mypy_has_no_additional_dependencies(self) -> None:
        """mypy must not pin the unresolvable ``types-all`` meta-package."""
        hooks = LANGUAGE_CONFIGS["python"]["hooks"][4]["hooks"]
        assert "additional_dependencies" not in hooks[0]

    # TypeScript Configuration - Exact Tests
    def test_typescript_pre_commit_hooks_repo_url_exact(self) -> None:
        """Test TypeScript pre-commit-hooks repo URL is exact."""
        repo = LANGUAGE_CONFIGS["typescript"]["hooks"][0]
        assert repo["repo"] == "https://github.com/pre-commit/pre-commit-hooks"

    def test_typescript_shellcheck_repo_url_exact(self) -> None:
        """Test TypeScript shellcheck repo URL is exact."""
        repo = LANGUAGE_CONFIGS["typescript"]["hooks"][2]
        assert repo["repo"] == "https://github.com/shellcheck-py/shellcheck-py"

    def test_typescript_detect_secrets_repo_url_exact(self) -> None:
        """Test TypeScript detect-secrets repo URL is exact."""
        repo = LANGUAGE_CONFIGS["typescript"]["hooks"][3]
        assert repo["repo"] == "https://github.com/Yelp/detect-secrets"

    def test_typescript_default_language_version_empty(self) -> None:
        """Test TypeScript default_language_version is empty dict."""
        config = LANGUAGE_CONFIGS["typescript"]["default_language_version"]
        assert not config

    # Go Configuration - Exact Tests
    def test_go_pre_commit_hooks_repo_url_exact(self) -> None:
        """Test Go pre-commit-hooks repo URL is exact."""
        repo = LANGUAGE_CONFIGS["go"]["hooks"][0]
        assert repo["repo"] == "https://github.com/pre-commit/pre-commit-hooks"

    def test_go_golangci_lint_repo_url_exact(self) -> None:
        """Test Go golangci-lint repo URL is exact."""
        repo = LANGUAGE_CONFIGS["go"]["hooks"][1]
        assert repo["repo"] == "https://github.com/golangci/golangci-lint"

    def test_go_golangci_lint_rev_exact(self) -> None:
        """Test Go golangci-lint rev is exact."""
        repo = LANGUAGE_CONFIGS["go"]["hooks"][1]
        assert repo["rev"] == "v1.55.2"

    def test_go_shellcheck_repo_url_exact(self) -> None:
        """Test Go shellcheck repo URL is exact."""
        repo = LANGUAGE_CONFIGS["go"]["hooks"][2]
        assert repo["repo"] == "https://github.com/shellcheck-py/shellcheck-py"

    def test_go_detect_secrets_repo_url_exact(self) -> None:
        """Test Go detect-secrets repo URL is exact."""
        repo = LANGUAGE_CONFIGS["go"]["hooks"][3]
        assert repo["repo"] == "https://github.com/Yelp/detect-secrets"

    def test_go_golangci_lint_hook_id_exact(self) -> None:
        """Test Go golangci-lint hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["go"]["hooks"][1]["hooks"]
        assert hooks[0]["id"] == "golangci-lint"

    def test_go_default_language_version_empty(self) -> None:
        """Test Go default_language_version is empty dict."""
        config = LANGUAGE_CONFIGS["go"]["default_language_version"]
        assert not config

    # Rust Configuration - Exact Tests
    def test_rust_pre_commit_hooks_repo_url_exact(self) -> None:
        """Test Rust pre-commit-hooks repo URL is exact."""
        repo = LANGUAGE_CONFIGS["rust"]["hooks"][0]
        assert repo["repo"] == "https://github.com/pre-commit/pre-commit-hooks"

    def test_rust_pre_commit_rust_repo_url_exact(self) -> None:
        """Test Rust pre-commit-rust repo URL is exact."""
        repo = LANGUAGE_CONFIGS["rust"]["hooks"][1]
        assert repo["repo"] == "https://github.com/doublify/pre-commit-rust"

    def test_rust_pre_commit_rust_rev_exact(self) -> None:
        """Test Rust pre-commit-rust rev is exact."""
        repo = LANGUAGE_CONFIGS["rust"]["hooks"][1]
        assert repo["rev"] == "v1.0"

    def test_rust_shellcheck_repo_url_exact(self) -> None:
        """Test Rust shellcheck repo URL is exact."""
        repo = LANGUAGE_CONFIGS["rust"]["hooks"][2]
        assert repo["repo"] == "https://github.com/shellcheck-py/shellcheck-py"

    def test_rust_detect_secrets_repo_url_exact(self) -> None:
        """Test Rust detect-secrets repo URL is exact."""
        repo = LANGUAGE_CONFIGS["rust"]["hooks"][3]
        assert repo["repo"] == "https://github.com/Yelp/detect-secrets"

    def test_rust_fmt_hook_id_exact(self) -> None:
        """Test Rust fmt hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["id"] == "fmt"

    def test_rust_fmt_hook_name_exact(self) -> None:
        """Test Rust fmt hook name is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["name"] == "Rustfmt"

    def test_rust_fmt_hook_entry_exact(self) -> None:
        """Test Rust fmt hook entry is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["entry"] == "cargo fmt --"

    def test_rust_fmt_hook_language_exact(self) -> None:
        """Test Rust fmt hook language is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["language"] == "system"

    def test_rust_fmt_hook_types_exact(self) -> None:
        """Test Rust fmt hook types are exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["types"] == ["rust"]

    def test_rust_fmt_hook_pass_filenames_exact(self) -> None:
        """Test Rust fmt hook pass_filenames is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[0]["pass_filenames"] is True

    def test_rust_clippy_hook_id_exact(self) -> None:
        """Test Rust clippy hook ID is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["id"] == "clippy"

    def test_rust_clippy_hook_name_exact(self) -> None:
        """Test Rust clippy hook name is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["name"] == "Clippy"

    def test_rust_clippy_hook_entry_exact(self) -> None:
        """Test Rust clippy hook entry is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["entry"] == "cargo clippy -- -D warnings"

    def test_rust_clippy_hook_language_exact(self) -> None:
        """Test Rust clippy hook language is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["language"] == "system"

    def test_rust_clippy_hook_types_exact(self) -> None:
        """Test Rust clippy hook types are exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["types"] == ["rust"]

    def test_rust_clippy_hook_pass_filenames_exact(self) -> None:
        """Test Rust clippy hook pass_filenames is exact."""
        hooks = LANGUAGE_CONFIGS["rust"]["hooks"][1]["hooks"]
        assert hooks[1]["pass_filenames"] is False

    def test_rust_default_language_version_empty(self) -> None:
        """Test Rust default_language_version is empty dict."""
        config = LANGUAGE_CONFIGS["rust"]["default_language_version"]
        assert not config

    # CI Configuration Exact Tests
    def test_ci_autofix_commit_msg_exact(self, mock_orchestrator: Mock) -> None:
        """Test CI autofix_commit_msg is exact."""
        generator = PreCommitGenerator(mock_orchestrator)
        config_dict = generator._build_config_dict("python", "test_project")
        expected = "style: auto-fix by pre-commit hooks"
        assert config_dict["ci"]["autofix_commit_msg"] == expected

    def test_ci_autoupdate_commit_msg_exact(self, mock_orchestrator: Mock) -> None:
        """Test CI autoupdate_commit_msg is exact."""
        generator = PreCommitGenerator(mock_orchestrator)
        config_dict = generator._build_config_dict("python", "test_project")
        expected = "chore: update pre-commit hooks"
        assert config_dict["ci"]["autoupdate_commit_msg"] == expected

    def test_ci_skip_is_empty_list(self, mock_orchestrator: Mock) -> None:
        """Test CI skip is empty list."""
        generator = PreCommitGenerator(mock_orchestrator)
        config_dict = generator._build_config_dict("python", "test_project")
        assert config_dict["ci"]["skip"] == []

    # Header Generation Exact Tests
    def test_header_first_line_exact(self, mock_orchestrator: Mock) -> None:
        """Test header first line is exact."""
        generator = PreCommitGenerator(mock_orchestrator)
        header = generator._generate_header("my-project")
        lines = header.split("\n")
        assert lines[0] == "# Pre-commit hooks configuration for my-project"

    def test_header_second_line_exact(self, mock_orchestrator: Mock) -> None:
        """Test header second line is exact."""
        generator = PreCommitGenerator(mock_orchestrator)
        header = generator._generate_header("my-project")
        lines = header.split("\n")
        assert lines[1] == "# Install: pre-commit install"

    def test_header_third_line_exact(self) -> None:
        """Test header third line is exact."""
        generator = PreCommitGenerator(Mock())
        header = generator._generate_header("my-project")
        lines = header.split("\n")
        assert lines[2] == "# Run manually: pre-commit run --all-files"


class TestLanguageConfigsStructureValidation:
    """Comprehensive validation tests for LANGUAGE_CONFIGS constant.

    These tests validate every key, value, and structure in LANGUAGE_CONFIGS
    to catch mutations in the constant data.
    """

    def test_all_repos_have_required_keys(self) -> None:
        """Test every repo in every language has required keys."""
        required_keys = {"repo", "rev", "hooks"}
        for language, config in LANGUAGE_CONFIGS.items():
            for idx, repo in enumerate(config["hooks"]):
                # Skip local hooks (id-only entries)
                if "id" in repo and "repo" not in repo:
                    continue
                # Skip `repo: local` blocks: pre-commit's schema defines
                # local repos without a rev (hooks declare entry/language
                # inline). Used by Swift's system-binary hooks.
                if repo.get("repo") == "local":
                    continue
                actual_keys = set(repo.keys())
                assert required_keys.issubset(actual_keys), (
                    f"{language} repo {idx} missing keys: "
                    f"{required_keys - actual_keys}"
                )

    def test_all_repos_have_hooks_key_exact_name(self) -> None:
        """Test 'hooks' key exists with exact spelling in all repos."""
        for language, config in LANGUAGE_CONFIGS.items():
            for idx, repo in enumerate(config["hooks"]):
                # Skip local hooks
                if "id" in repo and "repo" not in repo:
                    continue
                assert "hooks" in repo, f"{language} repo {idx} missing 'hooks' key"
                # Verify it's not a mutation like "XXhooksXX"
                keys_list = list(repo.keys())
                assert (
                    "hooks" in keys_list
                ), f"{language} repo {idx} has keys {keys_list} but not 'hooks'"

    def test_all_repos_hooks_are_non_empty_lists(self) -> None:
        """Test hooks value is a non-empty list in all repos."""
        for language, config in LANGUAGE_CONFIGS.items():
            for idx, repo in enumerate(config["hooks"]):
                # Skip local hooks
                if "id" in repo and "repo" not in repo:
                    continue
                hooks = repo.get("hooks", None)
                assert hooks is not None, f"{language} repo {idx} hooks is None"
                assert isinstance(
                    hooks, list
                ), f"{language} repo {idx} hooks is not a list: {type(hooks)}"
                assert hooks, f"{language} repo {idx} hooks is empty"

    def test_python_first_repo_has_16_hooks(self) -> None:
        """Test Python's pre-commit-hooks repo has exactly 16 hooks."""
        first_repo = LANGUAGE_CONFIGS["python"]["hooks"][0]
        assert len(first_repo["hooks"]) == 16

    def test_typescript_repos_exact_count(self) -> None:
        """Test TypeScript has exactly 4 repository configurations."""
        assert len(LANGUAGE_CONFIGS["typescript"]["hooks"]) == 4

    def test_go_repos_exact_count(self) -> None:
        """Test Go has exactly 4 repository configurations."""
        assert len(LANGUAGE_CONFIGS["go"]["hooks"]) == 4

    def test_rust_repos_exact_count(self) -> None:
        """Test Rust has exactly 4 repository configurations."""
        assert len(LANGUAGE_CONFIGS["rust"]["hooks"]) == 4

    def test_swift_repos_exact_count(self) -> None:
        """Test Swift has exactly 5 repository configurations."""
        assert len(LANGUAGE_CONFIGS["swift"]["hooks"]) == 5

    def test_kotlin_repos_exact_count(self) -> None:
        """Test Kotlin has exactly 5 repository configurations."""
        assert len(LANGUAGE_CONFIGS["kotlin"]["hooks"]) == 5

    def test_every_hook_has_id_key(self) -> None:
        """Test every individual hook has an 'id' key."""
        for language, config in LANGUAGE_CONFIGS.items():
            for repo_idx, repo in enumerate(config["hooks"]):
                # Get hooks list
                if "hooks" in repo:
                    hooks_list = repo["hooks"]
                elif "id" in repo:
                    # This is a local hook
                    continue
                else:
                    continue

                for hook_idx, hook in enumerate(hooks_list):
                    assert "id" in hook, (
                        f"{language} repo {repo_idx} hook {hook_idx} "
                        f"missing 'id' key: {hook}"
                    )

    def test_mixed_line_ending_has_args(self) -> None:
        """Test mixed-line-ending hook has 'args' key."""
        first_repo = LANGUAGE_CONFIGS["python"]["hooks"][0]
        mixed_line_hook = first_repo["hooks"][14]  # 15th hook
        assert mixed_line_hook["id"] == "mixed-line-ending"
        assert "args" in mixed_line_hook
        assert mixed_line_hook["args"] == ["--fix=lf"]

    def test_no_commit_to_branch_has_args(self) -> None:
        """Test no-commit-to-branch hook has 'args' key."""
        first_repo = LANGUAGE_CONFIGS["python"]["hooks"][0]
        no_commit_hook = first_repo["hooks"][15]  # 16th hook
        assert no_commit_hook["id"] == "no-commit-to-branch"
        assert "args" in no_commit_hook
        assert no_commit_hook["args"] == ["--branch", "main"]

    def test_all_repo_revs_are_non_empty_strings(self) -> None:
        """Test every repo rev is a non-empty string."""
        for language, config in LANGUAGE_CONFIGS.items():
            for idx, repo in enumerate(config["hooks"]):
                if "rev" in repo:
                    rev = repo["rev"]
                    assert isinstance(
                        rev, str
                    ), f"{language} repo {idx} rev is not string: {type(rev)}"
                    assert rev, f"{language} repo {idx} rev is empty"
                    # Verify it's not mutated (e.g., "XXv1.0XX")
                    assert not rev.startswith(
                        "XX"
                    ), f"{language} repo {idx} rev looks mutated: {rev}"
                    assert not rev.endswith(
                        "XX"
                    ), f"{language} repo {idx} rev looks mutated: {rev}"
