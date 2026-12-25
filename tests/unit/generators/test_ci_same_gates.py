"""CI runs the same two commands a developer runs (Java, C#, C++, Kotlin).

A generated project is green on its first CI run, and stays predictable,
only when CI adds no checks of its own. The workflow installs a toolchain
and then runs ``./scripts/check-all.sh`` in one job and
``pre-commit run --all-files`` in another. These tests keep raw tool
commands, unpinned downloads and drifting versions out of the templates.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from typing import Any

import pytest
import yaml

from start_green_stay_green.generators.ci import CIGenerator
from start_green_stay_green.generators.ci import LANGUAGE_CONFIGS
from start_green_stay_green.generators.precommit import GenerationConfig
from start_green_stay_green.generators.precommit import PreCommitGenerator
from start_green_stay_green.generators.scripts import ScriptConfig
from start_green_stay_green.generators.scripts import ScriptsGenerator
from start_green_stay_green.utils.java import JAVA_BUILD_JDK
from start_green_stay_green.utils.kotlin import GRADLE_WRAPPER_VERSION
from start_green_stay_green.utils.kotlin import KOTLIN_BUILD_JDK

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

LANGUAGES = ("java", "csharp", "cpp", "kotlin")

#: Languages whose dependency CVE scan is osv-scanner. C# uses NuGet's own.
OSV_LANGUAGES = ("java", "cpp", "kotlin")

#: Check tools that belong in scripts/, never in the workflow.
CHECK_COMMANDS = (
    "mvn ",
    "gradle ktlint",
    "gradle detekt",
    "gradle kover",
    "gradle assemble",
    "dotnet test",
    "dotnet format",
    "dotnet build",
    "clang-tidy -p",
    "clang-format --dry-run",
    "ctest",
    "lcov",
    "osv-scanner scan",
    "gitleaks detect",
)


def _workflow(language: str) -> dict[str, Any]:
    """Render and parse the workflow for ``language``."""
    rendered = CIGenerator(language=language).generate_workflow_from_template()
    assert rendered.is_valid
    parsed = yaml.safe_load(rendered.content)
    assert isinstance(parsed, dict)
    return parsed


def _content(language: str) -> str:
    """Return the rendered workflow text for ``language``."""
    return CIGenerator(language=language).generate_workflow_from_template().content


def _steps(workflow: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Yield every step of every job."""
    for job in workflow["jobs"].values():
        yield from job["steps"]


def _runs(steps: list[dict[str, Any]] | Iterator[dict[str, Any]]) -> list[str]:
    """Return the non-empty ``run`` commands of ``steps``."""
    return [step["run"].strip() for step in steps if step.get("run")]


def _setup_with(workflow: dict[str, Any], action: str) -> list[dict[str, Any]]:
    """Return the ``with`` mapping of every step that uses ``action``."""
    return [
        step["with"]
        for step in _steps(workflow)
        if step.get("uses", "").startswith(action)
    ]


@pytest.mark.parametrize("language", LANGUAGES)
class TestSameGatesAsLocal:
    """Every one of the four workflows has the same two-command shape."""

    def test_quality_job_runs_check_all_once_and_last(self, language: str) -> None:
        """check-all.sh is the quality job's only check, after the setup."""
        quality = _runs(_workflow(language)["jobs"]["quality"]["steps"])
        assert quality.count("./scripts/check-all.sh") == 1
        assert quality[-1] == "./scripts/check-all.sh"

    def test_precommit_job_runs_every_hook(self, language: str) -> None:
        """A second job runs the hooks a developer runs, at a pinned version."""
        last = _runs(_workflow(language)["jobs"]["pre-commit"]["steps"])[-1]
        assert 'python -m pip install "pre-commit==4.7.0"' in last
        assert "pre-commit run --all-files --show-diff-on-failure" in last

    def test_precommit_job_skips_no_hook(self, language: str) -> None:
        """Nothing is skipped in CI that runs locally."""
        assert "SKIP" not in _content(language)

    def test_workflow_calls_no_check_tool_directly(self, language: str) -> None:
        """Raw tool commands would let CI and local results drift apart."""
        for command in _runs(_steps(_workflow(language))):
            for tool in CHECK_COMMANDS:
                assert tool not in command, f"{language}: {tool!r} in {command!r}"

    def test_no_step_swallows_a_failure(self, language: str) -> None:
        """No step hides its exit code."""
        workflow = _workflow(language)
        assert not any("continue-on-error" in step for step in _steps(workflow))
        assert not any("|| true" in cmd for cmd in _runs(_steps(workflow)))

    def test_actions_are_pinned_to_current_majors(self, language: str) -> None:
        """Each action is on the major that runs on a supported Node."""
        majors = {
            "actions/checkout": "v7",
            "actions/setup-python": "v7",
            "actions/setup-java": "v6",
            "actions/setup-dotnet": "v6",
            "codecov/codecov-action": "v7",
        }
        used = [step["uses"] for step in _steps(_workflow(language)) if "uses" in step]
        assert used
        for reference in used:
            action, _, version = reference.partition("@")
            assert version == majors[action], reference

    def test_every_job_has_a_time_limit(self, language: str) -> None:
        """A hung download stops the job well before GitHub's six hours."""
        for name, job in _workflow(language)["jobs"].items():
            assert job["timeout-minutes"] <= 15, name

    def test_token_can_only_read(self, language: str) -> None:
        """The workflow never needs to write to the repository."""
        assert _workflow(language)["permissions"] == {"contents": "read"}

    def test_downloads_are_pinned(self, language: str) -> None:
        """No tool is fetched as "latest", so a run is repeatable."""
        assert "releases/latest" not in _content(language)
        assert "brew install" not in _content(language)

    def test_pins_live_on_the_jobs_that_use_them(self, language: str) -> None:
        """A tool two jobs install has one version."""
        pins: dict[str, str] = {}
        for job in _workflow(language)["jobs"].values():
            for name, version in job.get("env", {}).items():
                assert pins.setdefault(name, version) == version, name

    def test_nothing_is_exported_to_github_env(self, language: str) -> None:
        """No step writes GITHUB_ENV, the documented injection route."""
        commands = _runs(_steps(_workflow(language)))
        assert not any("GITHUB_ENV" in command for command in commands)


@pytest.mark.parametrize("language", OSV_LANGUAGES)
class TestOsvScannerInstall:
    """The CVE scanner is pinned and its download is verified."""

    def test_every_language_pins_the_same_version(self, language: str) -> None:
        """The three templates move to a new scanner together."""
        pin = re.compile(r'OSV_SCANNER_VERSION: "(\d+\.\d+\.\d+)"')
        assert pin.findall(_content(language)) == pin.findall(_content("java"))
        assert len(pin.findall(_content(language))) == 1

    def test_download_is_checked_before_it_is_installed(self, language: str) -> None:
        """The checksum is verified before the binary goes on PATH."""
        (install,) = (
            command
            for command in _runs(_steps(_workflow(language)))
            if "osv-scanner_linux_amd64" in command
        )
        assert install.index("sha256sum --check") < install.index("sudo install")


@pytest.mark.parametrize("language", ("java", "csharp"))
def test_codecov_upload_cannot_fail_ci(language: str) -> None:
    """A new project has no CODECOV_TOKEN; the bound lives in the manifest."""
    (upload,) = _setup_with(_workflow(language), "codecov/codecov-action")
    assert upload["fail_ci_if_error"] is False


class TestJavaWorkflow:
    """What only the Java workflow does."""

    def test_jobs(self) -> None:
        """The packaging build is part of check-all, not a third job."""
        assert set(_workflow("java")["jobs"]) == {"quality", "pre-commit"}

    def test_quality_runs_on_every_supported_jdk(self) -> None:
        """The matrix is the LTS JDKs in LANGUAGE_CONFIGS."""
        strategy = _workflow("java")["jobs"]["quality"]["strategy"]
        supported = LANGUAGE_CONFIGS["java"]["supported_versions"]
        assert strategy["matrix"]["java-version"] == supported
        assert strategy["fail-fast"] is False

    def test_precommit_uses_the_build_jdk(self) -> None:
        """The pre-commit job runs the JDK the README asks for."""
        versions = [
            setup["java-version"]
            for setup in _setup_with(_workflow("java"), "actions/setup-java")
        ]
        assert versions == ["${{ matrix.java-version }}", JAVA_BUILD_JDK]


class TestCsharpWorkflow:
    """What only the C# workflow does."""

    def test_jobs(self) -> None:
        """The Release build is part of check-all, not a third job."""
        assert set(_workflow("csharp")["jobs"]) == {"quality", "pre-commit"}

    def test_sdk_comes_from_global_json(self) -> None:
        """One file decides the SDK for CI and for the developer."""
        setups = _setup_with(_workflow("csharp"), "actions/setup-dotnet")
        assert setups == [{"global-json-file": "global.json"}] * 2


class TestCppWorkflow:
    """What only the C++ workflow does."""

    def test_jobs(self) -> None:
        """CI builds with the runner's GCC, the scaffold's only compiler."""
        assert set(_workflow("cpp")["jobs"]) == {"quality", "pre-commit"}

    def test_runner_image_is_pinned(self) -> None:
        """noble's clang-tidy is the same LLVM major as clang-format's pin."""
        for name, job in _workflow("cpp")["jobs"].items():
            assert job["runs-on"] == "ubuntu-24.04", name

    def test_tools_match_the_versions_the_scripts_name(self, tmp_path: Path) -> None:
        """CI installs exactly what each script's install hint asks for."""
        config = ScriptConfig(language="cpp", package_name="demo")
        scripts = ScriptsGenerator(tmp_path, config, project_root=tmp_path).generate()
        hints = "\n".join(path.read_text() for path in scripts.values())
        env = _workflow("cpp")["jobs"]["quality"]["env"]
        for tool in ("clang-format", "conan", "flawfinder", "gcovr", "lizard"):
            version = env[f"{tool.upper().replace('-', '_')}_VERSION"]
            assert set(re.findall(rf"{tool}==([\d.]*\d)", hints)) == {version}

    def test_clang_format_matches_the_hook(self) -> None:
        """CI and the pre-commit hook format with one version."""
        config = GenerationConfig(
            project_name="demo", language="cpp", language_config={}
        )
        rendered = PreCommitGenerator(None).generate(config)["content"]
        hook = next(
            repo
            for repo in yaml.safe_load(rendered)["repos"]
            if "clang-format" in repo["repo"]
        )
        env = _workflow("cpp")["jobs"]["quality"]["env"]
        assert hook["rev"] == f"v{env['CLANG_FORMAT_VERSION']}"

    @pytest.mark.parametrize("job", ["quality", "pre-commit"])
    def test_each_job_configures_the_build_once(self, job: str) -> None:
        """Every job needs build/compile_commands.json from CMake."""
        (configure,) = (
            command
            for command in _runs(_workflow("cpp")["jobs"][job]["steps"])
            if "conan install" in command
        )
        profile = configure.index("conan profile detect --exist-ok")
        install = configure.index(
            "conan install . --output-folder=build --build=missing"
        )
        assert profile < install < configure.index("cmake -B build -S .")
        assert "-DCMAKE_TOOLCHAIN_FILE=build/conan_toolchain.cmake" in configure

    def test_tizen_packaging_is_documented_not_stubbed(self) -> None:
        """No step pretends to build the .tpk that needs Tizen Studio."""
        assert "Tizen Studio" in _content("cpp")
        commands = _runs(_steps(_workflow("cpp")))
        assert not any("tizen" in command.lower() for command in commands)


class TestKotlinWorkflow:
    """What only the Kotlin workflow does."""

    def test_jobs(self) -> None:
        """The debug APK is built by check-all, not a third job."""
        assert set(_workflow("kotlin")["jobs"]) == {"quality", "pre-commit"}

    def test_gradle_matches_the_scaffold_pin(self) -> None:
        """Both jobs install the Gradle version the scaffold names."""
        for name, job in _workflow("kotlin")["jobs"].items():
            assert job["env"]["GRADLE_VERSION"] == GRADLE_WRAPPER_VERSION, name

    def test_gradle_download_is_checked_before_it_is_unpacked(self) -> None:
        """Both jobs verify the published checksum first."""
        installs = [
            command
            for command in _runs(_steps(_workflow("kotlin")))
            if "services.gradle.org" in command
        ]
        assert len(installs) == 2
        for command in installs:
            assert command.index("sha256sum --check") < command.index("unzip")

    def test_no_step_needs_the_missing_wrapper(self) -> None:
        """The scaffold ships no gradlew, so no step may call it."""
        assert not any("gradlew" in cmd for cmd in _runs(_steps(_workflow("kotlin"))))

    def test_jdk_is_the_supported_one(self) -> None:
        """Both jobs run Gradle on the JDK in LANGUAGE_CONFIGS."""
        setups = _setup_with(_workflow("kotlin"), "actions/setup-java")
        versions = [setup["java-version"] for setup in setups]
        assert versions == [KOTLIN_BUILD_JDK] * 2
        assert LANGUAGE_CONFIGS["kotlin"]["supported_versions"] == [KOTLIN_BUILD_JDK]
