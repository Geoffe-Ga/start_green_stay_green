"""Naming utilities for deriving language-specific identifiers.

Provides helpers for converting package names into the casing conventions
required by generated source code (e.g. Swift's UpperCamelCase type names).
"""

from __future__ import annotations

import keyword


def pascal_case(name: str) -> str:
    """Convert a separator-delimited name to PascalCase (UpperCamelCase).

    Both underscores and hyphens are treated as word separators, so
    ``test_project`` and ``test-project`` both become ``TestProject``.
    Empty segments produced by repeated or leading/trailing separators are
    dropped. This matches the casing required for Swift type and package
    names. No supported language lets a type name start with a digit, so
    such a name gains an ``App`` prefix.

    Args:
        name: The separator-delimited name to convert.

    Returns:
        The PascalCase form of ``name`` (an empty string if ``name`` has no
        word characters).
    """
    words = name.replace("-", "_").split("_")
    joined = "".join(word.capitalize() for word in words if word)
    return f"App{joined}" if joined[:1].isdigit() else joined


def package_identifier(project_name: str) -> str:
    """Turn a project name into a package name source code can import.

    A project may be called ``2048-game`` or ``class``, but neither is a
    valid identifier: ``import 2048_game`` doesn't parse. Those names gain
    an ``app_`` prefix.

    Args:
        project_name: The project's name as the user typed it.

    Returns:
        The name with hyphens turned into underscores, as an identifier
        that isn't a Python keyword.
    """
    name = project_name.replace("-", "_")
    if name[:1].isdigit() or keyword.iskeyword(name):
        return f"app_{name}"
    return name
