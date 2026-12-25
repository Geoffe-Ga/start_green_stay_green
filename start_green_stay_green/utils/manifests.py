"""Pinned dependency manifests and lockfiles for generated projects.

``reference/manifests/<language>/`` holds real manifest files. Generated
projects get byte-for-byte copies (apart from the project's name), so the
versions a new project starts with are the ones this repository tested, and
tools such as ``npm audit`` and Dependabot can read them here directly.
"""

from __future__ import annotations

from start_green_stay_green.utils.assets import ASSET_ROOT

REFERENCE_MANIFESTS_DIR = ASSET_ROOT / "reference" / "manifests"

# Stands in for the project's name inside the stored npm manifests.
MANIFEST_PROJECT_NAME = "project-name"


def read_manifest(language: str, filename: str) -> str:
    """Return a stored manifest file's content.

    Args:
        language: Language folder under ``reference/manifests``.
        filename: File to read from it.

    Returns:
        The file's text.
    """
    path = REFERENCE_MANIFESTS_DIR / language / filename
    return path.read_text(encoding="utf-8")
