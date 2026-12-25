"""Run the generated Java, C#, C++ and Kotlin scripts with stand-in tools.

Text assertions cannot show that a script fails when it should, so these
tests execute it. PATH holds only the coreutils the scripts use plus fake
build tools that log their arguments, so nothing real is built and
nothing is downloaded.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from start_green_stay_green.generators.scripts import ScriptConfig
from start_green_stay_green.generators.scripts import ScriptsGenerator

pytestmark = pytest.mark.skipif(
    os.name == "nt", reason="An isolated PATH needs POSIX symlinks"
)

LANGUAGES = ("java", "csharp", "cpp", "kotlin")

COREUTILS = ("bash", "basename", "cat", "dirname", "find", "grep", "mkdir")

#: Tools each security.sh needs, the CVE scanner last.
SECURITY_TOOLS = {
    "java": ("mvn", "osv-scanner"),
    "kotlin": ("gradle", "osv-scanner"),
    "cpp": ("flawfinder", "conan", "osv-scanner"),
}

#: The command each security.sh resolves the dependency list with. Offline,
#: this is the step that fails, before the scanner has anything to read.
RESOLVE_STEP = {
    "java": ("mvn", "cyclonedx:makeBom"),
    "kotlin": ("gradle", "--write-locks"),
    "cpp": ("conan", "lock create"),
}

CLEAN_REPORT = "The given project `demo` has no vulnerable packages"


@dataclass(frozen=True)
class Project:
    """A generated project with its own PATH and a log of tool calls."""

    root: Path
    tools: Path
    log: Path

    def add_tool(self, name: str, body: str = "exit 0") -> None:
        """Put a fake ``name`` on PATH that logs its call, then runs ``body``."""
        path = self.tools / name
        path.write_text(f'#!/bin/bash\necho "{name} $*" >> "{self.log}"\n{body}\n')
        path.chmod(0o755)

    def run(self, script: str, *args: str) -> subprocess.CompletedProcess[str]:
        """Run ``scripts/<script>`` with only the fake tools on PATH."""
        return subprocess.run(  # noqa: S603  # Issue #386: runs a script this test generated
            [str(self.tools / "bash"), str(self.root / "scripts" / script), *args],
            env={"PATH": str(self.tools)},
            capture_output=True,
            text=True,
            check=False,
        )

    @property
    def calls(self) -> list[str]:
        """Every fake tool call so far, in order."""
        return self.log.read_text().splitlines() if self.log.exists() else []


def _project(tmp_path: Path, language: str) -> Project:
    """Generate ``language``'s scripts next to an isolated PATH."""
    root = tmp_path / "project"
    config = ScriptConfig(language=language, package_name="demo")
    ScriptsGenerator(root / "scripts", config, project_root=root).generate()
    tools = tmp_path / "bin"
    tools.mkdir()
    for name in COREUTILS:
        real = shutil.which(name)
        assert real is not None
        (tools / name).symlink_to(real)
    return Project(root=root, tools=tools, log=tmp_path / "calls.log")


@pytest.mark.parametrize("language", LANGUAGES)
class TestCheckAll:
    """check-all.sh runs every gate and never rewrites the tree."""

    @staticmethod
    def _stub_gates(project: Project, failing: str = "") -> None:
        """Replace each gate with a stub that logs its arguments."""
        for name in ("format.sh", "lint.sh", "test.sh", "security.sh"):
            code = 1 if name == failing else 0
            path = project.root / "scripts" / name
            path.write_text(
                f'#!/bin/bash\necho "{name} $*" >> "{project.log}"\nexit {code}\n'
            )
            path.chmod(0o755)

    def test_runs_the_gates_in_order_without_writing(
        self, tmp_path: Path, language: str
    ) -> None:
        """The formatter gets --check, and the tests measure coverage."""
        project = _project(tmp_path, language)
        self._stub_gates(project)
        assert project.run("check-all.sh").returncode == 0
        assert [call.strip() for call in project.calls] == [
            "format.sh --check",
            "lint.sh",
            "test.sh --coverage",
            "security.sh",
        ]

    @pytest.mark.parametrize("gate", ["format.sh", "lint.sh", "test.sh", "security.sh"])
    def test_one_failing_gate_fails_the_run(
        self, tmp_path: Path, language: str, gate: str
    ) -> None:
        """The other gates still run, so one run reports every problem."""
        project = _project(tmp_path, language)
        self._stub_gates(project, failing=gate)
        assert project.run("check-all.sh").returncode == 1
        assert len(project.calls) == 4


class TestFormatDefaultsToCheck:
    """format.sh only writes when it is asked to with --fix."""

    @pytest.mark.parametrize(
        ("language", "tool", "check", "fix"),
        [
            ("java", "mvn", "spotless:check", "spotless:apply"),
            ("kotlin", "gradle", "ktlintCheck", "ktlintFormat"),
            ("csharp", "dotnet", "--verify-no-changes", "format"),
            ("cpp", "clang-format", "--dry-run --Werror", "-i"),
        ],
    )
    def test_check_is_the_default(
        self, tmp_path: Path, language: str, tool: str, check: str, fix: str
    ) -> None:
        """Bare format.sh and --check verify; --fix applies."""
        project = _project(tmp_path, language)
        project.add_tool(tool)
        for folder in ("src", "inc", "tests"):
            (project.root / folder).mkdir(parents=True)
            (project.root / folder / "file.cpp").touch()

        assert project.run("format.sh").returncode == 0
        assert project.run("format.sh", "--check").returncode == 0
        assert all(check in call for call in project.calls)

        project.log.unlink()
        assert project.run("format.sh", "--fix").returncode == 0
        assert any(fix in call for call in project.calls)
        assert not any(check in call for call in project.calls)


@pytest.mark.parametrize("language", sorted(SECURITY_TOOLS))
class TestOsvScan:
    """The dependency CVE scan can fail but cannot be skipped."""

    def _ready(self, tmp_path: Path, language: str) -> Project:
        project = _project(tmp_path, language)
        for tool in SECURITY_TOOLS[language]:
            project.add_tool(tool)
        return project

    def test_passes_after_scanning_the_resolved_dependencies(
        self, tmp_path: Path, language: str
    ) -> None:
        """The scanner reads the list the build tool just resolved."""
        project = self._ready(tmp_path, language)
        result = project.run("security.sh")
        assert result.returncode == 0, result.stderr
        lockfile = {
            "java": "target/bom.json",
            "kotlin": "app/build/gradle.lockfile",
            "cpp": "build/conan.lock",
        }[language]
        assert project.calls[-1] == (f"osv-scanner scan source --lockfile {lockfile}")

    def test_missing_tool_fails_with_the_install_command(
        self, tmp_path: Path, language: str
    ) -> None:
        """A missing tool is a failure, never a silent skip."""
        for tool in SECURITY_TOOLS[language]:
            project = self._ready(tmp_path / tool, language)
            (project.tools / tool).unlink()
            result = project.run("security.sh")
            assert result.returncode == 1, tool
            assert f"{tool} not found" in result.stderr
            assert "nstall" in result.stderr

    def test_finding_fails(self, tmp_path: Path, language: str) -> None:
        """osv-scanner exits 1 on a finding and 127+ when it cannot run."""
        project = self._ready(tmp_path, language)
        for code in (1, 127, 128):
            project.add_tool("osv-scanner", f"exit {code}")
            assert project.run("security.sh").returncode == 1

    def test_unresolved_dependencies_fail_before_the_scan(
        self, tmp_path: Path, language: str
    ) -> None:
        """Offline, a list left from an earlier run must not be scanned."""
        project = self._ready(tmp_path, language)
        tool, step = RESOLVE_STEP[language]
        project.add_tool(tool, f'[[ "$*" != *"{step}"* ]] || exit 1')
        result = project.run("security.sh")
        assert result.returncode == 1
        assert "Could not" in result.stderr
        assert step in project.calls[-1]
        assert not any(call.startswith("osv-scanner") for call in project.calls)


class TestCsharpVulnerableScan:
    """`dotnet list package --vulnerable` exits 0 on findings."""

    @pytest.mark.parametrize(
        ("report", "code"),
        [
            (CLEAN_REPORT, 0),
            ("Project `demo` has the following vulnerable packages", 1),
            ("The report could not be read", 1),
            ("", 1),
        ],
    )
    def test_verdict_comes_from_the_report(
        self, tmp_path: Path, report: str, code: int
    ) -> None:
        """Only a report that says the project is clean passes."""
        project = _project(tmp_path, "csharp")
        project.add_tool("dotnet", f"[ \"$1\" != list ] || echo '{report}'")
        assert project.run("security.sh").returncode == code
        assert "dotnet list package --vulnerable --include-transitive" in project.calls

    @pytest.mark.parametrize("step", ["restore", "list"])
    def test_offline_scan_fails(self, tmp_path: Path, step: str) -> None:
        """No network means no verdict, so the gate fails."""
        project = _project(tmp_path, "csharp")
        project.add_tool("dotnet", f'[ "$1" != {step} ] || exit 1')
        assert project.run("security.sh").returncode == 1


class TestKotlinWrapper:
    """The scaffold ships no Gradle wrapper; the scripts work either way."""

    def test_uses_the_wrapper_once_there_is_one(self, tmp_path: Path) -> None:
        """A project that ran `gradle wrapper` builds with its own version."""
        project = _project(tmp_path, "kotlin")
        project.add_tool("gradle")
        project.run("lint.sh")
        assert project.calls == ["gradle -q detekt"]

        wrapper = project.root / "gradlew"
        wrapper.write_text(f'#!/bin/bash\necho "gradlew $*" >> "{project.log}"\n')
        wrapper.chmod(0o755)
        project.run("lint.sh")
        assert project.calls[1:] == ["gradlew -q detekt"]

    def test_neither_fails_with_the_install_command(self, tmp_path: Path) -> None:
        """No Gradle at all is a failure that says how to fix it."""
        result = _project(tmp_path, "kotlin").run("lint.sh")
        assert result.returncode == 1
        assert "brew install gradle" in result.stderr
