"""Command line for the clicklist skill. Run ``clicklist.py --help``.

A clicklist lives in one folder, by default ``~/.clicklist/<slug>``: ``spec.json`` is what Claude
writes, ``links.json`` the link report, ``state.json`` the reader's progress, and ``page.html`` the
page that is built from all three.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

from clicklist_kit import STATUSES, links, render, spec, state

LABEL = {"todo": "to do", "done": "done", "deferred": "deferred", "wontdo": "won't do"}


class CliError(RuntimeError):
    """A failure to show the user, without a traceback."""


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _folder(path: str) -> Path:
    target = Path(path).expanduser()
    folder = target.parent if target.name == "spec.json" else target
    if not (folder / "spec.json").is_file():
        raise CliError(f"no spec.json in {folder}")
    return folder


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CliError(f"cannot read {path}: {exc}") from exc


def _read_json(path: Path) -> Any:
    try:
        return json.loads(_read(path))
    except ValueError as exc:
        raise CliError(f"cannot read {path}: {exc}") from exc


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _checked_spec(data: Any, where: object) -> dict[str, Any]:
    try:
        warnings = spec.validate(data)
    except spec.SpecError as exc:
        raise CliError(f"{where} is invalid:\n  " + "\n  ".join(exc.problems)) from exc
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    return dict(data)


def _load_spec(folder: Path) -> dict[str, Any]:
    path = folder / "spec.json"
    return _checked_spec(_read_json(path), path)


def _checked_state(raw: Any, slug: str, where: object) -> dict[str, Any]:
    try:
        return state.clean(raw, slug, _now())
    except state.StateError as exc:
        raise CliError(f"cannot use the progress in {where}: {exc}") from exc


def _load_state(folder: Path, slug: str) -> dict[str, Any] | None:
    path = folder / "state.json"
    return _checked_state(_read_json(path), slug, path) if path.is_file() else None


# ---- commands --------------------------------------------------------------


def cmd_validate(args: argparse.Namespace) -> int:
    """Check spec.json against every rule."""
    data = _load_spec(_folder(args.folder))
    print(f"spec ok: {len(data['sections'])} sections, {len(spec.step_ids(data))} steps")
    return 0


def cmd_links(args: argparse.Namespace) -> int:
    """Check every link and write links.json."""
    folder = _folder(args.folder)
    found = spec.iter_links(_load_spec(folder))
    results = links.check_links(found)
    _write_json(folder / "links.json", links.report(found, results))
    for result in results:
        print(links.format_line(result))
        for where in result.where:
            print(f"       in {where}")
    failed = sum(1 for result in results if not result.passed)
    print(f"\n{len(results) - failed} of {len(results)} links pass")
    if failed:
        print("Fix each FAIL (find the right URL; never drop a step to pass), then run this again.")
    return 1 if failed else 0


def cmd_build(args: argparse.Namespace) -> int:
    """Render page.html, with saved progress filled in."""
    folder = _folder(args.folder)
    data = _load_spec(folder)
    report_path = folder / "links.json"
    report: Any = _read_json(report_path) if report_path.is_file() else None
    problem = links.report_problem(report, spec.iter_links(data), _now())
    if problem:
        raise CliError(problem)
    page = render.render(data, report, _load_state(folder, data["slug"]))
    (folder / "page.html").write_text(page, encoding="utf-8")
    print(folder / "page.html")
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    """Save the progress that the reader pasted."""
    folder = _folder(args.folder)
    slug = _load_spec(folder)["slug"]
    text = sys.stdin.read() if args.file == "-" else _read(Path(args.file))
    try:
        incoming = state.clean(state.parse(text), slug, _now())
    except state.StateError as exc:
        raise CliError(f"cannot use the pasted progress: {exc}") from exc
    # It ends up on the page, which others may see.
    secrets = spec.find_secrets(incoming, "progress")
    if secrets:
        raise CliError("cannot use the pasted progress:\n  " + "\n  ".join(secrets))
    existing = _load_state(folder, slug)
    if existing and not args.replace and state.is_older(incoming, existing):
        raise CliError(
            f"the progress here is newer ({existing['saved_at']}) than the pasted copy "
            f"({incoming['saved_at']}); compare them, then pass --replace to use the pasted one"
        )
    _write_json(folder / "state.json", incoming)
    print(f"saved {folder / 'state.json'}")
    return 0


def cmd_unpack(args: argparse.Namespace) -> int:
    """Get a folder back from its built page."""
    try:
        raw_spec, raw_state = render.unpack(_read(Path(args.page)))
    except render.PageError as exc:
        raise CliError(f"cannot unpack {args.page}: {exc}") from exc
    # Someone else may have made the page. The slug rule also keeps "../" out of the folder name.
    data = _checked_spec(raw_spec, args.page)
    home = Path(os.environ.get("CLICKLIST_HOME") or Path.home() / ".clicklist")
    folder = Path(args.dir).expanduser() if args.dir else home / data["slug"]
    local = folder / "spec.json"
    if local.is_file() and _read_json(local) != data and not args.replace:
        raise CliError(f"{local} differs from the one in the page; pass --replace to overwrite it")
    progress = _checked_state(raw_state, data["slug"], args.page) if raw_state is not None else None
    existing = _load_state(folder, data["slug"])
    folder.mkdir(parents=True, exist_ok=True)
    _write_json(local, data)
    if progress and not (existing and state.is_older(progress, existing)):
        _write_json(folder / "state.json", progress)
    print(f"unpacked into {folder}; run `links` before the next build")
    return 0


def summarize(data: dict[str, Any], progress: dict[str, Any] | None) -> dict[str, Any]:
    """Progress and the notes still waiting for Claude, as plain data."""
    progress = progress or {"steps": {}, "notes": {}, "comments": "", "saved_at": None}
    totals = dict.fromkeys(STATUSES, 0)
    sections = []
    for i, section in enumerate(data["sections"], 1):
        steps = []
        for j, step in enumerate(section["steps"], 1):
            status = progress["steps"].get(step["id"], "todo")
            totals[status] += 1
            steps.append({"n": f"{i}.{j}", "id": step["id"], "text": step["text"], "status": status})
        note = progress["notes"].get(section["id"], "").strip()
        sha = spec.note_sha(note) if note else None
        answered = {answer["note_sha"] for answer in data.get("answers", {}).get(section["id"], [])}
        sections.append(
            {
                "n": i,
                "id": section["id"],
                "title": section["title"],
                "steps": steps,
                "note": note,
                "note_sha": sha,
                "needs_reply": bool(note) and sha not in answered,
            }
        )
    return {
        "title": data["title"],
        "saved_at": progress["saved_at"],
        "totals": totals,
        "sections": sections,
        "comments": progress["comments"].strip(),
    }


def _indent(text: str) -> str:
    return "   | " + text.replace("\n", "\n   | ")


def _print_summary(summary: dict[str, Any]) -> None:
    totals = summary["totals"]
    print(summary["title"])
    print(
        f"{totals['done']} of {sum(totals.values())} done, {totals['deferred']} deferred, "
        f"{totals['wontdo']} won't do, {totals['todo']} to do (saved {summary['saved_at'] or 'never'})\n"
    )
    for section in summary["sections"]:
        done = sum(1 for step in section["steps"] if step["status"] == "done")
        print(f"{section['n']}. {section['title']} ({done}/{len(section['steps'])} done)")
        for step in section["steps"]:
            if step["status"] in ("deferred", "wontdo"):
                print(f"   {LABEL[step['status']]}: {step['n']} {step['text']}")
        if section["note"]:
            flag = "NEEDS REPLY" if section["needs_reply"] else "already answered"
            print(f"   note [{flag}] section={section['id']} note_sha={section['note_sha']}")
            print(_indent(section["note"]))
    if summary["comments"]:
        print("\ncomments:\n" + _indent(summary["comments"]))


def cmd_pending(args: argparse.Namespace) -> int:
    """Show progress, skipped steps and the notes that need a reply."""
    folder = _folder(args.folder)
    data = _load_spec(folder)
    summary = summarize(data, _load_state(folder, data["slug"]))
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        _print_summary(summary)
    waiting = sum(1 for section in summary["sections"] if section["needs_reply"])
    print(f"\n{waiting} note(s) need a reply", file=sys.stderr)
    return 0


def parser() -> argparse.ArgumentParser:
    """The command line's own parser."""
    top = argparse.ArgumentParser(
        prog="clicklist.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = top.add_subparsers(dest="command", required=True)

    def add(name: str, func: Any) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=func.__doc__)
        command.set_defaults(func=func)
        return command

    for name, func in (("validate", cmd_validate), ("links", cmd_links), ("build", cmd_build)):
        add(name, func).add_argument("folder")
    command = add("import", cmd_import)
    command.add_argument("folder")
    command.add_argument("file", help="the pasted message or its JSON, or - for standard input")
    command.add_argument("--replace", action="store_true", help="use it even if it is older")
    command = add("pending", cmd_pending)
    command.add_argument("folder")
    command.add_argument("--json", action="store_true")
    command = add("unpack", cmd_unpack)
    command.add_argument("page", help="a page.html that this skill built")
    command.add_argument("--dir", help="default: $CLICKLIST_HOME/<slug> or ~/.clicklist/<slug>")
    command.add_argument("--replace", action="store_true", help="overwrite a spec that differs")
    return top


def main(argv: list[str] | None = None) -> int:
    """Run one command and return its exit code."""
    args = parser().parse_args(argv)
    try:
        return int(args.func(args))
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
