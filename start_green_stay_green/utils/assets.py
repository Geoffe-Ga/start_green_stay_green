"""Locate the reference files that generators copy and render.

The files live at the repository root (``reference/``, ``templates/``,
``.claude/agents/``, ...), outside the Python package. The wheel bundles
them under ``start_green_stay_green/_assets/`` with the same relative
paths (see ``[tool.hatch.build.targets.wheel.force-include]`` in
``pyproject.toml``), so ``green`` also works when it is installed with
pipx and no checkout exists.
"""

from __future__ import annotations

from pathlib import Path

#: Directory inside the installed package that holds the bundled files.
BUNDLED_ASSETS_DIR_NAME = "_assets"

#: pip compiles the bundled ``.py`` files on install, which leaves these
#: directories among the assets. They must never reach a generated project.
BYTECODE_DIR_NAME = "__pycache__"


def resolve_asset_root(package_dir: Path) -> Path:
    """Return the directory that asset paths are relative to.

    Args:
        package_dir: The ``start_green_stay_green`` package directory.

    Returns:
        The bundled assets directory when the package was installed from a
        wheel, otherwise the repository root that contains the package.
    """
    bundled = package_dir / BUNDLED_ASSETS_DIR_NAME
    if bundled.is_dir():
        return bundled
    return package_dir.parent


#: Root for every asset path, e.g. ``ASSET_ROOT / "reference" / "ci"``.
ASSET_ROOT = resolve_asset_root(Path(__file__).parent.parent)
