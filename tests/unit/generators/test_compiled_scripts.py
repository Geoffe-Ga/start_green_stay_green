"""Run the generated Go, Rust and Swift gate scripts against stand-in tools."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from start_green_stay_green.generators.compiled_scripts import render_compiled_scripts
from start_green_stay_green.generators.scripts import ScriptConfig
from start_green_stay_green.generators.scripts import ScriptsGenerator
from start_green_stay_green.utils.fs import make_executable
from start_green_stay_green.utils.go import GOVULNCHECK_VERSION
from start_green_stay_green.utils.go import GREMLINS_VERSION
from start_green_stay_green.utils.rust import CARGO_AUDIT_VERSION
from start_green_stay_green.utils.rust import CARGO_LLVM_COV_VERSION
from start_green_stay_green.utils.rust import CARGO_MUTANTS_VERSION
from start_green_stay_green.utils.rust import LIZARD_VERSION

LANGUAGES = ("go", "rust", "swift")
SCRIPTS = [
    (language, name)
    for language in LANGUAGES
    for name in sorted(render_compiled_scripts(language))
]

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the stand-in tools need POSIX executable bits"
)


class Project:
    """A generated project whose tools are small stand-in shell scripts."""

    #: Real programs the scripts may use.
    REAL_TOOLS = ("awk", "bash", "cat", "chmod", "dirname", "tr", "wc")

    def __init__(self, root: Path, language: str) -> None:
        """Generate the scripts for ``language`` under ``root``."""
        self.root = root
        self.log = root / "calls.log"
        self.bin = root / "bin"
        self.bin.mkdir()
        for tool in self.REAL_TOOLS:
            real = shutil.which(tool)
            assert real is not None, f"{tool} not found on PATH"
            (self.bin / tool).symlink_to(real)
        (self.bin / "python3").symlink_to(sys.executable)
        ScriptsGenerator(
            root / "scripts",
            ScriptConfig(language=language, package_name="demo"),
            project_root=root,
        ).generate()
        if language == "rust":
            (root / "Cargo.lock").touch()

    def add_tool(self, name: str, body: str = "") -> None:
        """Add a stand-in that logs its arguments, then runs ``body``."""
        path = self.bin / name
        path.write_text(
            f'#!/usr/bin/env bash\necho "{name} $*" >> "{self.log}"\n{body}\n',
            encoding="utf-8",
        )
        make_executable(path)

    def replace_script(self, name: str, body: str) -> None:
        """Replace one gate script with a stand-in."""
        path = self.root / "scripts" / name
        path.write_text(f"#!/usr/bin/env bash\n{body}\n", encoding="utf-8")
        make_executable(path)

    def run(self, name: str, *args: str) -> subprocess.CompletedProcess[str]:
        """Run a script with only the stand-ins on PATH."""
        bash = shutil.which("bash")
        assert bash is not None, "bash not found on PATH"
        return subprocess.run(  # noqa: S603  # Issue #643: runs generated content, no untrusted input
            [bash, str(self.root / "scripts" / name), *args],
            capture_output=True,
            text=True,
            check=False,
            env={"PATH": str(self.bin), "HOME": str(self.root)},
        )

    def calls(self) -> list[str]:
        """List the stand-in calls so far."""
        if not self.log.exists():
            return []
        return self.log.read_text(encoding="utf-8").splitlines()


class TestEveryScript:
    """What all the scripts have in common."""

    @pytest.mark.parametrize(("language", "name"), SCRIPTS)
    def test_help_explains_the_script(
        self, tmp_path: Path, language: str, name: str
    ) -> None:
        """--help exits 0 without running a tool."""
        result = Project(tmp_path, language).run(name, "--help")
        assert result.returncode == 0, result.stderr
        assert f"Usage: {name}" in result.stdout

    @pytest.mark.parametrize(("language", "name"), SCRIPTS)
    def test_unknown_option_is_refused(
        self, tmp_path: Path, language: str, name: str
    ) -> None:
        """A typo exits 2 instead of running the gate."""
        result = Project(tmp_path, language).run(name, "--bogus")
        assert result.returncode == 2
        assert "Unknown option: --bogus" in result.stderr

    def test_multi_language_scripts_find_the_project_root(self, tmp_path: Path) -> None:
        """Scripts in scripts/<language>/ still run at the project root."""
        scripts = ScriptsGenerator(
            tmp_path / "scripts" / "go",
            ScriptConfig(language="go", package_name="demo"),
            project_root=tmp_path,
        ).generate()
        assert 'cd "$SCRIPT_DIR/../.."' in scripts["test.sh"].read_text()


class TestCheckAll:
    """check-all.sh is the gate that CI runs."""

    GATES = ("format.sh", "lint.sh", "test.sh", "build.sh", "security.sh")

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_runs_every_gate_in_check_mode(self, tmp_path: Path, language: str) -> None:
        """Formatting is only checked, and coverage is enforced."""
        project = Project(tmp_path, language)
        for gate in self.GATES:
            project.replace_script(gate, f'echo "{gate} $*" >> "{project.log}"')

        result = project.run("check-all.sh")

        assert result.returncode == 0, result.stderr
        assert [call.strip() for call in project.calls()] == [
            "format.sh --check",
            "lint.sh",
            "test.sh --coverage",
            "build.sh",
            "security.sh",
        ]

    @pytest.mark.parametrize("language", LANGUAGES)
    def test_one_failure_fails_the_run_but_not_the_other_gates(
        self, tmp_path: Path, language: str
    ) -> None:
        """A failed gate is named, and the later ones still run."""
        project = Project(tmp_path, language)
        for gate in self.GATES:
            project.replace_script(gate, f'echo "{gate}" >> "{project.log}"')
        project.replace_script("lint.sh", "exit 1")

        result = project.run("check-all.sh")

        assert result.returncode == 1
        assert "Failed checks: Lint" in result.stderr
        assert project.calls()[-1] == "security.sh"

    def test_verbose_reaches_the_gates(self, tmp_path: Path) -> None:
        """--verbose is passed on after a gate's own arguments."""
        project = Project(tmp_path, "rust")
        for gate in self.GATES:
            project.replace_script(gate, f'echo "{gate} $*" >> "{project.log}"')

        project.run("check-all.sh", "--verbose")

        assert project.calls()[0] == "format.sh --check --verbose"
        assert project.calls()[1] == "lint.sh --verbose"


class TestFormat:
    """format.sh writes only when asked to."""

    @pytest.mark.parametrize("args", [(), ("--check",)])
    def test_checks_by_default(self, tmp_path: Path, args: tuple[str, ...]) -> None:
        """Without --fix, rustfmt gets --check."""
        project = Project(tmp_path, "rust")
        project.add_tool("cargo")
        assert project.run("format.sh", *args).returncode == 0
        assert project.calls() == ["cargo fmt --all -- --check"]

    def test_fix_writes(self, tmp_path: Path) -> None:
        """--fix lets rustfmt write."""
        project = Project(tmp_path, "rust")
        project.add_tool("cargo")
        assert project.run("format.sh", "--fix").returncode == 0
        assert project.calls() == ["cargo fmt --all"]

    def test_swift_fix_writes(self, tmp_path: Path) -> None:
        """--fix lets swift-format write the same files that the check reads."""
        project = Project(tmp_path, "swift")
        project.add_tool("swift")
        assert project.run("format.sh", "--fix").returncode == 0
        assert project.calls() == [
            "swift format format --in-place --recursive Package.swift Sources Tests"
        ]

    def test_swift_checks_strictly(self, tmp_path: Path) -> None:
        """Every swift-format finding fails the check."""
        project = Project(tmp_path, "swift")
        project.add_tool("swift", "exit 1")
        result = project.run("format.sh")
        assert result.returncode == 1
        assert "./scripts/format.sh --fix" in result.stderr
        assert project.calls() == [
            "swift format lint --strict --recursive Package.swift Sources Tests"
        ]


class TestMissingTools:
    """A missing tool fails the gate and names its install command."""

    @pytest.mark.parametrize(
        ("language", "name", "args", "hint"),
        [
            (
                "rust",
                "test.sh",
                ("--coverage",),
                f"cargo install --locked cargo-llvm-cov@{CARGO_LLVM_COV_VERSION}\n",
            ),
            (
                "rust",
                "security.sh",
                (),
                f"cargo install --locked cargo-audit@{CARGO_AUDIT_VERSION}\n",
            ),
            (
                "rust",
                "mutation.sh",
                (),
                f"cargo install --locked cargo-mutants@{CARGO_MUTANTS_VERSION}\n",
            ),
            (
                "rust",
                "lint.sh",
                (),
                f"pipx install lizard=={LIZARD_VERSION}\n",
            ),
            ("swift", "lint.sh", (), "brew install swiftlint\n"),
            ("swift", "security.sh", (), "brew install periphery\n"),
        ],
    )
    def test_missing_tool_fails_with_its_install_command(
        self,
        tmp_path: Path,
        language: str,
        name: str,
        args: tuple[str, ...],
        hint: str,
    ) -> None:
        """No gate passes by skipping its tool."""
        project = Project(tmp_path, language)
        project.add_tool("cargo")
        result = project.run(name, *args)
        assert result.returncode == 2
        assert hint in result.stderr
        assert not project.calls()


class TestSwiftSecurity:
    """osv-scanner is needed only when there is something to scan."""

    @pytest.mark.parametrize(("has_dependencies", "code"), [(False, 0), (True, 2)])
    def test_osv_scanner_is_required_for_dependencies(
        self, tmp_path: Path, code: int, *, has_dependencies: bool
    ) -> None:
        """Package.resolved exists once the package has a dependency."""
        project = Project(tmp_path, "swift")
        project.add_tool("periphery")
        if has_dependencies:
            (tmp_path / "Package.resolved").touch()

        result = project.run("security.sh")

        assert result.returncode == code
        assert ("brew install osv-scanner" in result.stderr) is has_dependencies


class TestRustComplexity:
    """lint.sh stops at 10 paths through a function, as other languages do."""

    @pytest.mark.parametrize("too_complex", [False, True])
    def test_lizard_decides_after_clippy(
        self, tmp_path: Path, *, too_complex: bool
    ) -> None:
        """It reads every crate of the project, but nothing Cargo built."""
        project = Project(tmp_path, "rust")
        project.add_tool("cargo")
        project.add_tool("lizard", f"exit {int(too_complex)}")

        result = project.run("lint.sh")

        assert result.returncode == int(too_complex)
        assert ("exceed cyclomatic complexity 10" in result.stderr) is too_complex
        assert project.calls()[-1] == (
            "lizard --languages rust --exclude ./target/* --CCN 10 ."
        )


class TestRustCoverage:
    """Coverage mode runs every test that a plain run does."""

    @pytest.mark.parametrize("has_library", [True, False])
    def test_doc_tests_run_for_a_library(
        self, tmp_path: Path, *, has_library: bool
    ) -> None:
        """cargo llvm-cov skips them, and a program has none."""
        project = Project(tmp_path, "rust")
        project.add_tool("cargo", "[[ $* != *--doc* ]]")
        project.add_tool("cargo-llvm-cov")
        if has_library:
            (tmp_path / "src").mkdir()
            (tmp_path / "src/lib.rs").touch()

        result = project.run("test.sh", "--coverage")

        assert result.returncode == int(has_library)
        assert ("Doc tests failed" in result.stderr) is has_library


class TestRustLockfile:
    """An older Rust project gains the gates before it has a Cargo.lock."""

    @pytest.mark.parametrize(
        ("name", "args"),
        [
            ("lint.sh", ()),
            ("test.sh", ()),
            ("test.sh", ("--coverage",)),
            ("build.sh", ()),
            ("security.sh", ()),
        ],
    )
    def test_a_missing_lockfile_is_created_first(
        self, tmp_path: Path, name: str, args: tuple[str, ...]
    ) -> None:
        """`--locked` would otherwise refuse to run."""
        project = Project(tmp_path, "rust")
        (tmp_path / "Cargo.lock").unlink()
        project.add_tool("cargo")
        project.add_tool("cargo-llvm-cov")
        project.add_tool("cargo-audit")
        project.add_tool("lizard")

        result = project.run(name, *args)

        assert result.returncode == 0, result.stderr
        assert "commit it" in result.stdout
        assert project.calls()[0] == "cargo generate-lockfile"

    def test_a_lockfile_is_left_alone(self, tmp_path: Path) -> None:
        """The versions someone committed never change under them."""
        project = Project(tmp_path, "rust")
        project.add_tool("cargo")
        assert project.run("build.sh").returncode == 0
        assert project.calls() == ["cargo build --locked --release"]


class TestGoGates:
    """The Go gates run pinned tools through the go command."""

    @staticmethod
    def _project(root: Path, percent: str = "100.0%") -> Project:
        """Create a project whose ``go`` reports ``percent`` coverage."""
        project = Project(root, "go")
        project.add_tool(
            "go",
            f"""\
case "$1 $2" in
    "env GOVERSION") echo go9.9.9 ;;
    "tool cover") echo "total: (statements) {percent}" ;;
    "run "*) echo "toolchain $GOTOOLCHAIN" >> "{project.log}" ;;
esac""",
        )
        return project

    @pytest.mark.parametrize("name", ["format.sh", "lint.sh", "security.sh"])
    def test_tools_are_built_with_the_projects_go(
        self, tmp_path: Path, name: str
    ) -> None:
        """An older Go on the machine doesn't build an outdated linter."""
        project = self._project(tmp_path)
        assert project.run(name).returncode == 0
        assert project.calls()[-1] == "toolchain go9.9.9"

    @pytest.mark.parametrize(
        ("name", "tool"),
        [
            ("security.sh", f"govulncheck@v{GOVULNCHECK_VERSION}"),
            ("mutation.sh", f"gremlins@v{GREMLINS_VERSION}"),
        ],
    )
    def test_tools_have_exact_versions(
        self, tmp_path: Path, name: str, tool: str
    ) -> None:
        """A gate that fetches the latest tool could change overnight."""
        project = self._project(tmp_path)
        project.run(name)
        assert any(tool in call for call in project.calls())

    @pytest.mark.parametrize(("percent", "code"), [("90.0%", 0), ("89.9%", 1)])
    def test_coverage_threshold(self, tmp_path: Path, percent: str, code: int) -> None:
        """90% passes and anything below it fails."""
        result = self._project(tmp_path, percent).run("test.sh", "--coverage")
        assert result.returncode == code

    def test_coverage_is_not_enforced_without_the_flag(self, tmp_path: Path) -> None:
        """A quick test run ignores the threshold."""
        assert self._project(tmp_path, "0.0%").run("test.sh").returncode == 0

    def test_build_leaves_no_program_behind(self, tmp_path: Path) -> None:
        """`go build` would write a single main package to the project root."""
        project = self._project(tmp_path)
        assert project.run("build.sh").returncode == 0
        assert project.calls() == ["go build -o /dev/null ./..."]

    @pytest.mark.parametrize(("status", "code"), [(0, 0), (10, 1), (11, 1), (1, 2)])
    def test_mutation_exit_codes(self, tmp_path: Path, status: int, code: int) -> None:
        """A missed threshold exits 1, and a broken tool exits 2."""
        project = Project(tmp_path, "go")
        project.add_tool(
            "go",
            f"""\
case "$1 $2" in
    "env GOVERSION") echo go9.9.9 ;;
    "env GOPATH") echo "{tmp_path}" ;;
    "install "*)
        printf '#!/usr/bin/env bash\\nexit {status}\\n' > "$GOBIN/gremlins"
        chmod +x "$GOBIN/gremlins"
        ;;
esac""",
        )
        assert project.run("mutation.sh").returncode == code


class TestRustMutation:
    """scripts/mutation.sh scores what cargo-mutants reports."""

    @staticmethod
    def _run(
        root: Path, *args: str, caught: int = 0, missed: int = 0, status: int = 0
    ) -> subprocess.CompletedProcess[str]:
        """Run the gate over the given outcomes."""
        project = Project(root, "rust")
        project.add_tool("cargo-mutants")
        project.add_tool("cargo", f"exit {status}")
        outcomes = root / "mutants.out"
        outcomes.mkdir()
        (outcomes / "caught.txt").write_text("m\n" * caught, encoding="utf-8")
        (outcomes / "missed.txt").write_text("m\n" * missed, encoding="utf-8")
        return project.run("mutation.sh", *args)

    @pytest.mark.parametrize(("caught", "missed", "code"), [(4, 1, 0), (79, 21, 1)])
    def test_score_threshold(
        self, tmp_path: Path, caught: int, missed: int, code: int
    ) -> None:
        """80% passes and anything below it fails."""
        result = self._run(tmp_path, caught=caught, missed=missed, status=2)
        assert result.returncode == code

    def test_min_score_option(self, tmp_path: Path) -> None:
        """--min-score moves the threshold."""
        result = self._run(tmp_path, "--min-score", "50", caught=1, missed=1, status=2)
        assert result.returncode == 0

    @pytest.mark.parametrize("args", [("--min-score",), ("--min-score", "high")])
    def test_min_score_needs_a_number(
        self, tmp_path: Path, args: tuple[str, ...]
    ) -> None:
        """A missing or odd value is refused, never read as zero."""
        assert self._run(tmp_path, *args, caught=1).returncode == 2

    def test_no_mutants_is_an_error(self, tmp_path: Path) -> None:
        """Nothing tested is not a pass."""
        assert self._run(tmp_path).returncode == 2

    def test_tool_error_is_not_a_score(self, tmp_path: Path) -> None:
        """A failing baseline exits 2 even with old outcomes around."""
        assert self._run(tmp_path, caught=5, status=4).returncode == 2


class TestSwiftGates:
    """The Swift gates, with Xcode's tools replaced."""

    @staticmethod
    def _coverage(root: Path, covered: int) -> subprocess.CompletedProcess[str]:
        """Run the coverage gate with ``covered`` of 10 source lines covered."""
        report = root / "report.json"
        files = [
            {"filename": "/p/Sources/demo/A.swift", "covered": covered, "count": 10},
            # Must not lift the result.
            {"filename": "/p/Tests/demoTests/T.swift", "covered": 90, "count": 90},
        ]
        data = [
            {
                "files": [
                    {
                        "filename": item["filename"],
                        "summary": {
                            "lines": {
                                "covered": item["covered"],
                                "count": item["count"],
                            }
                        },
                    }
                    for item in files
                ]
            }
        ]
        report.write_text(json.dumps({"data": data}), encoding="utf-8")
        project = Project(root, "swift")
        project.add_tool(
            "swift",
            f'if [[ $2 == --show-codecov-path ]]; then echo "{report}"; fi',
        )
        return project.run("test.sh", "--coverage")

    @pytest.mark.parametrize(("covered", "code"), [(9, 0), (8, 1)])
    def test_coverage_counts_only_sources(
        self, tmp_path: Path, covered: int, code: int
    ) -> None:
        """Test files, always fully covered, don't count."""
        assert self._coverage(tmp_path, covered).returncode == code

    @pytest.mark.parametrize("container", ["workspace", "project"])
    def test_build_uses_the_scheme_xcode_lists(
        self, tmp_path: Path, container: str
    ) -> None:
        """Xcode lists a package's schemes under one of two keys."""
        listing = json.dumps({container: {"schemes": ["Demo-Package"]}})
        project = Project(tmp_path, "swift")
        project.add_tool("xcodebuild", f"[[ $1 == -list ]] && echo '{listing}'; true")

        assert project.run("build.sh").returncode == 0

        build = project.calls()[-1]
        assert "-scheme Demo-Package" in build
        assert "generic/platform=watchOS Simulator" in build

    @pytest.mark.parametrize("has_dependencies", [True, False])
    def test_dependencies_are_scanned_once_there_are_some(
        self, tmp_path: Path, *, has_dependencies: bool
    ) -> None:
        """A package without dependencies has no Package.resolved to read."""
        project = Project(tmp_path, "swift")
        project.add_tool("osv-scanner")
        project.add_tool("periphery")
        if has_dependencies:
            (tmp_path / "Package.resolved").write_text("{}", encoding="utf-8")

        assert project.run("security.sh").returncode == 0

        scanned = any(call.startswith("osv-scanner") for call in project.calls())
        assert scanned is has_dependencies
        assert project.calls()[-1] == "periphery scan --strict"
