"""One repository with a folder for each language, called its sides.

``green init -l python:backend -l typescript:frontend`` generates a whole
project in each folder, the same one a single-language run would make. This
module renders what those folders share at the top of the repository: the
scripts, the CI workflow, the pre-commit configuration and the README. The
workflow and the hooks are built from the single-language ones, so a fix to
either reaches both layouts.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any
from typing import Final
from typing import TYPE_CHECKING

import yaml

from start_green_stay_green.generators.ci import PRE_COMMIT_VERSION
from start_green_stay_green.generators.gitignore import LANGUAGE_PATTERNS

if TYPE_CHECKING:
    from collections.abc import Mapping
    from collections.abc import Sequence

#: What to call each language that can be a side. The others keep working at
#: the top of a repository.
SIDE_LANGUAGES: Final[dict[str, str]] = {
    "python": "Python",
    "typescript": "TypeScript",
}

#: Scripts at the top that run a side's own script of the same name. Every
#: side has all of them.
SHARED_SCRIPTS: Final[tuple[str, ...]] = (
    "build.sh",
    "check-all.sh",
    "fix-all.sh",
    "format.sh",
    "lint.sh",
    "mutation.sh",
    "security.sh",
    "test.sh",
    "typecheck.sh",
)

#: How long each CI job took in a new project, and when that was measured: the
#: slowest job of each kind in this repository's First Run workflow.
MEASURED_ON: Final = "December 25, 2026"
JOB_TIMES: Final = {
    "python": "50 seconds",
    "typescript": "30 seconds",
    "shared": "35 seconds",
}

_CHECK_ALL: Final = "./scripts/check-all.sh"
_FOLDER_NAME: Final = re.compile(r"[a-z][a-z0-9_-]*")
_RESERVED_FOLDERS: Final = frozenset({"docs", "plans", "scripts"}) | {
    pattern.removesuffix("/")
    for patterns in LANGUAGE_PATTERNS.values()
    for pattern in patterns
}
_LOCKFILES: Final = {"npm": "package-lock.json"}


@dataclass(frozen=True)
class Side:
    """One language and the folder that holds its project.

    Attributes:
        language: A key of :data:`SIDE_LANGUAGES`.
        folder: Folder name at the top of the repository.
    """

    language: str
    folder: str

    def __post_init__(self) -> None:
        """Validate the language and the folder's name.

        Raises:
            ValueError: If the language can't be a side, or the name is
                unusable or already means something else.
        """
        if self.language not in SIDE_LANGUAGES:
            msg = (
                f"A folder of its own works for {' and '.join(SIDE_LANGUAGES)}, "
                f"not for {self.language!r}"
            )
            raise ValueError(msg)
        if not _FOLDER_NAME.fullmatch(self.folder):
            msg = (
                f"Not a folder name: {self.folder!r}. Use small letters, digits, "
                "- and _, and start with a letter"
            )
            raise ValueError(msg)
        if self.folder in _RESERVED_FOLDERS:
            msg = f"The folder {self.folder!r} already has another use here"
            raise ValueError(msg)

    @property
    def display_name(self) -> str:
        """The language as people write it."""
        return SIDE_LANGUAGES[self.language]


def parse_sides(values: Sequence[str]) -> tuple[Side, ...]:
    """Read ``language:folder`` values.

    Args:
        values: What the user passed to ``--language``, split at commas.

    Returns:
        The sides in the user's order, or nothing when no value names a
        folder.

    Raises:
        ValueError: If only some values name a folder, a language or a
            folder comes twice, or one of them can't be used.
    """
    pairs = [value.partition(":") for value in values]
    colons = {colon for _, colon, _ in pairs}
    if ":" not in colons:
        return ()
    if len(colons) > 1:
        msg = "Give every language a folder, like python:backend, or none of them"
        raise ValueError(msg)
    languages, _, folders = zip(*pairs, strict=True)
    _refuse_repeats("language", languages)
    _refuse_repeats("folder", folders)
    return tuple(map(Side, languages, folders))


def _refuse_repeats(kind: str, names: Sequence[str]) -> None:
    """Raise if a name comes twice.

    Args:
        kind: What the names are, for the message.
        names: The names in the user's order.

    Raises:
        ValueError: If one of them is repeated.
    """
    if len(set(names)) < len(names):
        msg = f"Each {kind} can be used once: {', '.join(names)}"
        raise ValueError(msg)


def setup_commands(sides: Sequence[Side], activate: str) -> list[str]:
    """List the commands that install every side's tools, from the top folder.

    Args:
        sides: The project's sides.
        activate: How this shell activates ``.venv`` in the current folder.

    Returns:
        Commands in order.
    """
    commands = []
    for side in sides:
        folder = side.folder
        if side.language == "python":
            commands += [
                f"python -m venv {folder}/.venv",
                activate.replace(".venv", f"{folder}/.venv", 1),
                (
                    f"python -m pip install -r {folder}/requirements.txt "
                    f"-r {folder}/requirements-dev.txt"
                ),
            ]
        else:
            commands.append(f"npm ci --prefix {folder}")
    return commands


def render_scripts(sides: Sequence[Side]) -> dict[str, str]:
    """Render the scripts at the top of the repository.

    Args:
        sides: The project's sides.

    Returns:
        Script name to content. ``each-side.sh`` does the work, and the
        others name the script it should run.
    """
    folders = [side.folder for side in sides]
    scripts = {"each-side.sh": _EACH_SIDE.replace("__SIDES__", " ".join(folders))}
    for name in SHARED_SCRIPTS:
        scripts[name] = _DELEGATE.replace("__SCRIPT__", name)
    return scripts


def compose_workflow(
    name: str, sides: Sequence[Side], workflows: Mapping[str, str]
) -> str:
    """Put the sides' workflows into one, with separate jobs for each side.

    The jobs run at the same time, and carry the side's name, so a red check
    says which side broke. The pre-commit step is left out of them because
    its hooks cover the whole repository: see :func:`shared_job`.

    Args:
        name: The combined workflow's name.
        sides: The project's sides.
        workflows: Language to its single-language workflow. Triggers and
            permissions come from the first side's.

    Returns:
        Workflow YAML.

    Raises:
        ValueError: A single-language workflow doesn't have exactly one job.
    """
    header = workflows[sides[0].language].partition("\njobs:\n")[0]
    header = re.sub(r"^name: .*$", f"name: {name}", header, count=1, flags=re.MULTILINE)
    jobs = {
        side.folder: _side_job(side, _only_job(side, workflows[side.language]))
        for side in sides
    }
    body = _indent(_dump(jobs), 2)
    # An empty line before each step and each further job, as in the originals
    spaced = re.sub(r"\n(?=  [\w-]+:\n|      - name:)", "\n\n", body)
    return f"{header}\njobs:\n{spaced}"


def _only_job(side: Side, workflow: str) -> dict[str, Any]:
    """Return the one job of a single-language workflow.

    A job takes its side's folder as its name, so a second one would push the
    first out of the combined workflow, and nothing would say so.

    Args:
        side: The side it belongs to.
        workflow: The single-language workflow.

    Returns:
        The job.

    Raises:
        ValueError: There isn't exactly one.
    """
    jobs: dict[str, dict[str, Any]] = yaml.safe_load(workflow)["jobs"]
    if len(jobs) != 1:
        msg = (
            f"The {side.display_name} workflow has these jobs: {', '.join(jobs)}. "
            "A folder can hold one."
        )
        raise ValueError(msg)
    return next(iter(jobs.values()))


def _side_job(side: Side, job: Mapping[str, Any]) -> dict[str, Any]:
    """Move one job of a single-language workflow into its side.

    Args:
        side: The side it checks.
        job: The job as the single-language workflow has it.

    Returns:
        The job, working in the side's folder.
    """
    steps = [
        _side_step(side, step)
        for step in job["steps"]
        if "pre-commit run" not in step.get("run", "")
    ]
    axes = job.get("strategy", {}).get("matrix", {})
    versions = "".join(f" ${{{{ matrix.{axis} }}}}" for axis in axes)
    label = f"{side.folder}: {side.display_name}{versions}"
    return {**job, "name": label, "steps": steps}


def _side_step(side: Side, step: Mapping[str, Any]) -> dict[str, Any]:
    """Point one step at the side's folder.

    Args:
        side: The side it belongs to.
        step: The step as the single-language workflow has it.

    Returns:
        The step. The full check goes through the script at the top, so CI
        and a developer still run the same command.
    """
    if step.get("run") == _CHECK_ALL:
        return {**step, "run": f"{_CHECK_ALL} {side.folder}"}
    if "run" in step:
        return {**step, "working-directory": side.folder}
    if "with" in step:
        return {**step, "with": _side_inputs(side, step["with"])}
    return dict(step)


def _side_inputs(side: Side, inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Tell a toolchain action where the side keeps its lockfiles.

    Args:
        side: The side the action prepares.
        inputs: The action's inputs in the single-language workflow.

    Returns:
        The inputs. An action looks for a lockfile at the top unless its
        inputs say otherwise.
    """
    listed = inputs.get("cache-dependency-path") or _LOCKFILES[inputs["cache"]]
    paths = [f"{side.folder}/{path}" for path in listed.split()]
    return {**inputs, "cache-dependency-path": "\n".join(paths)}


def shared_job(hooks: Mapping[str, Any]) -> str:
    """Render the CI job for the files no side owns.

    The hooks that need a side's tools are skipped here, because each runs
    a script that the side's own ``check-all.sh`` runs too.

    Args:
        hooks: What :func:`merge_hooks` returned.

    Returns:
        YAML to append to a composed workflow.
    """
    skipped = [
        hook["id"]
        for repo in hooks["repos"]
        if repo["repo"] == "local"
        for hook in repo["hooks"]
    ]
    return _SHARED_JOB.replace("__SKIP__", ",".join(skipped)).replace(
        "__VERSION__", PRE_COMMIT_VERSION
    )


def merge_hooks(sides: Sequence[Side], configs: Mapping[str, str]) -> dict[str, Any]:
    """Merge the sides' pre-commit configurations.

    A hook that runs a side's script gets the side's name and only looks at
    the side's files. Every other hook is listed once.

    Args:
        sides: The project's sides.
        configs: Language to its single-language configuration.

    Returns:
        The merged configuration.
    """
    parsed = {side.folder: yaml.safe_load(configs[side.language]) for side in sides}
    everything = [repo for config in parsed.values() for repo in config["repos"]]
    own = [
        {"repo": "local", "hooks": _own_hooks(folder, config["repos"])}
        for folder, config in parsed.items()
    ]
    merged: dict[str, Any] = dict(parsed[sides[0].folder])
    merged["repos"] = [*_shared_repos(everything), *own]
    return merged


def _own_hooks(folder: str, repos: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """List the hooks that run a side's scripts.

    Args:
        folder: The side's folder.
        repos: The side's single-language ``repos``.

    Returns:
        Those hooks, limited to the side.
    """
    local = [repo for repo in repos if repo["repo"] == "local"]
    return [_side_hook(folder, hook) for repo in local for hook in repo["hooks"]]


def _shared_repos(repos: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """List every published hook once.

    Args:
        repos: The ``repos`` of all sides, one after the other.

    Returns:
        One entry for each repository, with the hooks any side uses.
    """
    merged: dict[str, dict[str, Any]] = {}
    for repo in filter(lambda repo: repo["repo"] != "local", repos):
        entry = merged.setdefault(repo["repo"], {**repo, "hooks": []})
        known = {hook["id"] for hook in entry["hooks"]}
        entry["hooks"] += [hook for hook in repo["hooks"] if hook["id"] not in known]
    return list(merged.values())


def _side_hook(folder: str, hook: Mapping[str, Any]) -> dict[str, Any]:
    """Limit one local hook to a side.

    Args:
        folder: The side's folder.
        hook: The hook as the single-language configuration has it.

    Returns:
        The hook with the side's name, script and files.
    """
    return {
        **hook,
        "id": f"{folder}-{hook['id']}",
        "name": f"{folder}: {hook['name']}",
        "entry": hook["entry"].replace("./scripts/", f"./{folder}/scripts/"),
        "files": f"^{folder}/",
    }


def render_hooks(project_name: str, config: Mapping[str, Any]) -> str:
    """Write a merged pre-commit configuration as YAML.

    Args:
        project_name: The project's name.
        config: What :func:`merge_hooks` returned.

    Returns:
        Content for ``.pre-commit-config.yaml``.
    """
    return (
        f"# Pre-commit hooks for {project_name}\n"
        "# Install: pre-commit install\n"
        "# Run by hand: pre-commit run --all-files\n\n"
        f"{_dump(config)}"
    )


def render_readme(project_name: str, sides: Sequence[Side], license_text: str) -> str:
    """Render the README at the top of the repository.

    Args:
        project_name: The project's name.
        sides: The project's sides.
        license_text: Body of the License section.

    Returns:
        Content for ``README.md``.
    """
    rows = [
        f"| [`{side.folder}/`]({side.folder}/README.md) | {side.display_name} |"
        for side in sides
    ]
    setup = setup_commands(sides, "source .venv/bin/activate")
    values = {
        "__NAME__": project_name,
        "__LANGUAGES__": " and ".join(side.display_name for side in sides),
        "__ROWS__": "\n".join(rows),
        "__SETUP__": "\n".join([*setup, "pre-commit install"]),
        "__FIRST__": sides[0].folder,
        "__MEASURED_ON__": MEASURED_ON,
        "__TIMES__": "\n".join(
            [
                *(f"| {s.folder} | {JOB_TIMES[s.language]} |" for s in sides),
                f"| Shared files | {JOB_TIMES['shared']} |",
            ]
        ),
        "__LICENSE__": license_text,
    }
    text = _README
    for token, value in values.items():
        text = text.replace(token, value)
    return text


def render_side_readme(project_name: str, side: Side, package_name: str) -> str:
    """Render the README inside one side's folder.

    Args:
        project_name: The project's name.
        side: The side.
        package_name: The Python package's name.

    Returns:
        Content for the folder's ``README.md``.
    """
    start = {
        "python": f"python -m {package_name}.main",
        "typescript": "npm run build\nnpm start",
    }[side.language]
    return f"""\
# {project_name}: {side.folder}

The {side.display_name} side of [{project_name}](../README.md), which says how
to set it up. Run these from this folder:

```bash
# Start it
{start}

# Run every check on this side
{_CHECK_ALL}
```

[scripts/README.md](scripts/README.md) lists the single checks.
"""


class _BlockDumper(yaml.SafeDumper):
    """Writes text of several lines as a block, the way people do."""

    def increase_indent(
        self,
        flow: bool = False,  # noqa: FBT001, FBT002  # PyYAML's signature
        indentless: bool = False,  # noqa: FBT001, FBT002  # as above
    ) -> None:
        """Indent the items of a list below its key, whatever PyYAML asks."""
        del indentless
        super().increase_indent(flow, indentless=False)


def _represent_text(dumper: yaml.SafeDumper, text: str) -> yaml.ScalarNode:
    """Choose block style for text with line breaks."""
    style = "|" if "\n" in text else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", text, style=style)


_BlockDumper.add_representer(str, _represent_text)


def _dump(data: Mapping[str, Any]) -> str:
    """Write YAML with keys in their given order."""
    text: str = yaml.dump(
        dict(data), Dumper=_BlockDumper, sort_keys=False, allow_unicode=True, width=1000
    )
    return text


def _indent(text: str, spaces: int) -> str:
    """Indent every line that has something on it."""
    return "".join(
        f"{' ' * spaces}{line}" if line.strip() else line
        for line in text.splitlines(keepends=True)
    )


_EACH_SIDE: Final = r"""#!/usr/bin/env bash
# scripts/each-side.sh - Run a script of the same name in each side
# Usage: ./scripts/each-side.sh SCRIPT [SIDE...] [OPTIONS]

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

SIDES=(__SIDES__)

if [[ $# -eq 0 ]]; then
    echo "Usage: ./scripts/each-side.sh SCRIPT [SIDE...] [OPTIONS]" >&2
    exit 2
fi
SCRIPT=$1
shift

if [[ ${1:-} == --help ]]; then
    cat << EOF
Usage: ./scripts/$SCRIPT [SIDE...] [OPTIONS]

Run SIDE/scripts/$SCRIPT in each side you name, or in all of them:
${SIDES[*]}. Options go to those scripts.

EXIT CODES:
    0           Passed in every side
    1           Failed in at least one side
    2           There's no such side
EOF
    exit 0
fi

chosen=()
while [[ $# -gt 0 && $1 != -* ]]; do
    if [[ " ${SIDES[*]} " != *" $1 "* ]]; then
        echo "Error: no side is called '$1'. There are: ${SIDES[*]}" >&2
        exit 2
    fi
    chosen+=("$1")
    shift
done
if [[ ${#chosen[@]} -eq 0 ]]; then
    chosen=("${SIDES[@]}")
fi

# The sides share nothing, so they run at the same time. Each one's output
# waits in a file, and is shown in one piece when that side is done. The trap
# runs only when this script ends: Bash doesn't pass it on to the sides.
OUTPUT=$(mktemp -d)
trap 'rm -rf "$OUTPUT"' EXIT

run_side() {
    local side=$1 result=0
    shift
    SECONDS=0
    "./$side/scripts/$SCRIPT" "$@" > "$OUTPUT/$side" 2>&1 || result=$?
    echo "##### $side took ${SECONDS}s" >> "$OUTPUT/$side"
    return "$result"
}

jobs=()
for side in "${chosen[@]}"; do
    echo "Running $SCRIPT in $side"
    run_side "$side" "$@" &
    jobs+=("$!")
done

failed=()
for i in "${!chosen[@]}"; do
    if ! wait "${jobs[$i]}"; then
        failed+=("${chosen[$i]}")
    fi
    echo ""
    echo "##### ${chosen[$i]}: $SCRIPT"
    cat "$OUTPUT/${chosen[$i]}"
done
echo ""

if [[ ${#failed[@]} -gt 0 ]]; then
    echo "✗ $SCRIPT failed in: ${failed[*]}" >&2
    exit 1
fi
echo "✓ $SCRIPT passed in: ${chosen[*]}"
"""

_DELEGATE: Final = """#!/usr/bin/env bash
# scripts/__SCRIPT__ - Run each side's own __SCRIPT__
# Usage: ./scripts/__SCRIPT__ [SIDE...] [OPTIONS]

exec "$(dirname "${BASH_SOURCE[0]}")/each-side.sh" __SCRIPT__ "$@"
"""

_SHARED_JOB: Final = """
  # The files no side owns. A side's own hooks run the same scripts as its
  # check-all.sh, in the job above that has its tools.
  shared:
    name: Shared files
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout code
        uses: actions/checkout@v7

      - name: Keep the hooks' tools between runs
        uses: actions/cache@v6
        with:
          path: ~/.cache/pre-commit
          key: pre-commit-${{ runner.os }}-${{ hashFiles('.pre-commit-config.yaml') }}

      - name: Run pre-commit hooks
        env:
          SKIP: __SKIP__
        run: |
          pipx install pre-commit==__VERSION__
          pre-commit run --all-files --show-diff-on-failure
"""

_README: Final = """\
# __NAME__

__LANGUAGES__ in one repository, generated with
[Start Green Stay Green](https://github.com/Geoffe-Ga/start_green_stay_green).

| Folder | Language |
| --- | --- |
__ROWS__

Each folder is a whole project with its own dependencies, tests and scripts.

## Set up

```bash
__SETUP__
```

## Check your work

```bash
# Everything, as CI does
./scripts/check-all.sh

# One side
./scripts/check-all.sh __FIRST__

# Fix what can be fixed for you
./scripts/fix-all.sh
```

Every script in `scripts/` works this way: it runs the script of the same name
in each folder, and says which side failed. CI runs the sides at the same time,
in jobs named after their folders.

## How long CI takes

The jobs run at the same time, so a full run takes about as long as the slowest
one. These are from a new project on GitHub's free machines, on __MEASURED_ON__:

| Job | Time |
| --- | --- |
__TIMES__

Yours grow with your code. GitHub stops a job after 15 minutes, and
`check-all.sh` prints how long each side took on your machine.

## License

__LICENSE__
"""
