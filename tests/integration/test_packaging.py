"""The published package works with no checkout present.

``green init`` copies files that live outside the Python package. These
tests build the real sdist and wheel, unpack the wheel away from the
repository, and require the unpacked copy to generate exactly what the
checkout generates. Nothing here needs the network: the build runs with
the hatchling already installed, and pip only unpacks the wheel.
``scripts/verify-package.sh`` covers the networked half, a real pipx
install.
"""

from __future__ import annotations

from importlib.metadata import PathDistribution
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tomllib

import pytest

from tests.conftest import get_env_without_api_keys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT_NAME = "packaged_app"
COMMAND_TIMEOUT_SECONDS = 300
RUN_CLI = "from start_green_stay_green.cli import app; app()"

# Generated files carry the moment they were written; nothing else may differ.
_TIMESTAMP = re.compile(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(\+00:00|Z)")


def _run(
    command: list[str], cwd: Path, *, python_path: Path | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``command`` and fail the test with its output if it fails."""
    env = get_env_without_api_keys()
    env.pop("PYTHONPATH", None)
    env["PYTHONUTF8"] = "1"
    if python_path is not None:
        env["PYTHONPATH"] = str(python_path)
    result = subprocess.run(  # noqa: S603 - fixed argv, this interpreter
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=COMMAND_TIMEOUT_SECONDS,
        check=False,
    )
    assert result.returncode == 0, f"{command}\n{result.stdout}\n{result.stderr}"
    return result


def _build(source: Path, target: str, output_dir: Path) -> Path:
    """Build one distribution of ``source`` with the installed hatchling."""
    _run(
        [
            sys.executable,
            "-m",
            "hatchling",
            "build",
            "-t",
            target,
            "-d",
            str(output_dir),
        ],
        cwd=source,
    )
    (built,) = output_dir.iterdir()
    return built


@pytest.fixture(scope="module")
def installed(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Unpack a wheel built from the sdist, as PyPI users receive it."""
    work = tmp_path_factory.mktemp("package")
    sdist = _build(PROJECT_ROOT, "sdist", work / "sdist")
    with tarfile.open(sdist) as archive:
        archive.extractall(work / "source", filter="data")
    (source,) = (work / "source").iterdir()
    wheel = _build(source, "wheel", work / "wheel")

    site = work / "site"
    pip = [sys.executable, "-m", "pip", "install", "--quiet", "--no-deps"]
    _run([*pip, "--no-index", "--target", str(site), str(wheel)], cwd=work)
    return site


@pytest.fixture(scope="module")
def distribution(installed: Path) -> PathDistribution:
    """Metadata of the installed package."""
    (dist_info,) = installed.glob("*.dist-info")
    return PathDistribution(dist_info)


def _init(language: str, python_path: Path, work: Path) -> dict[str, bytes]:
    """Generate a project and return its files, timestamps masked."""
    work.mkdir()
    _run(
        [
            sys.executable,
            "-c",
            RUN_CLI,
            "init",
            "--project-name",
            PROJECT_NAME,
            "--language",
            language,
            "--output-dir",
            str(work),
            "--agent",
            "claude",
            "--agent",
            "agents-md",
            "--with-ralph-loop",
            "--enable-live-dashboard",
            "--offline",
            "--no-interactive",
        ],
        cwd=work,
        python_path=python_path,
    )
    project = work / PROJECT_NAME
    return {
        _label(path, project): _TIMESTAMP.sub(b"<timestamp>", path.read_bytes())
        for path in project.rglob("*")
        if path.is_file()
    }


def _label(path: Path, project: Path) -> str:
    """Name a file by its relative path, plus its executable bit on POSIX."""
    name = path.relative_to(project).as_posix()
    return f"{name} [x]" if os.name != "nt" and os.access(path, os.X_OK) else name


def test_installed_copy_is_the_one_under_test(installed: Path, tmp_path: Path) -> None:
    """Guard: an editable install of the checkout must not answer instead."""
    probe = (
        "import start_green_stay_green.cli as c;"
        "from start_green_stay_green.utils.assets import ASSET_ROOT;"
        "print(c.__file__); print(ASSET_ROOT)"
    )
    result = _run([sys.executable, "-c", probe], cwd=tmp_path, python_path=installed)

    module_file, asset_root = map(Path, result.stdout.split("\n")[:2])
    package = installed / "start_green_stay_green"
    assert module_file == package / "cli.py"
    assert asset_root == package / "_assets"


def test_installed_copy_generates_what_the_checkout_generates(
    installed: Path, language: str, tmp_path: Path
) -> None:
    """Every language: same files, same bytes, same executable bits."""
    from_checkout = _init(language, PROJECT_ROOT, tmp_path / "checkout")
    from_installed = _init(language, installed, tmp_path / "installed")

    assert sorted(from_installed) == sorted(from_checkout)
    changed = [n for n in from_checkout if from_installed[n] != from_checkout[n]]
    assert changed == []


def test_repository_gate_runner_is_not_shipped(installed: Path) -> None:
    """The gates act on a checkout; from an install they would edit site-packages."""
    assert not (installed / "start_green_stay_green" / "gates").exists()


def test_commands_all_start_the_cli(distribution: PathDistribution) -> None:
    """``green``, its fallback, and the name ``uvx``/``pipx run`` look for."""
    commands = {entry.name: entry.value for entry in distribution.entry_points}

    assert commands == dict.fromkeys(
        ("green", "sgsg", "start-green-stay-green"), "start_green_stay_green.cli:app"
    )


def test_readme_has_no_links_that_break_on_pypi(installed: Path) -> None:
    """PyPI shows the README on its own, so relative links lead nowhere."""
    (metadata,) = installed.glob("*.dist-info/METADATA")
    readme = metadata.read_text(encoding="utf-8")
    targets = re.findall(r"\]\(([^)\s]+)", readme)

    assert targets
    relative = [t for t in targets if not t.startswith(("https://", "#"))]
    assert relative == []


def test_version_is_the_same_everywhere(
    distribution: PathDistribution, installed: Path, tmp_path: Path
) -> None:
    """pyproject.toml, the package metadata and ``green version`` agree."""
    pyproject = tomllib.loads(
        (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    version = pyproject["project"]["version"]
    result = _run(
        [sys.executable, "-c", RUN_CLI, "version"], cwd=tmp_path, python_path=installed
    )

    assert distribution.version == version
    assert pyproject["tool"]["commitizen"]["version"] == version
    assert version in result.stdout
