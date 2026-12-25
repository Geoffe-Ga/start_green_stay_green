"""Ruby naming helpers and pinned gem versions (#373).

Provides a single source of truth for the CamelCase Ruby module name
derived from a project's package name, shared by the Ruby scaffold's
structure and tests generators: the ``module`` declaration in
``lib/{package_name}.rb`` and the constant the RSpec scaffold
describes both derive from :func:`ruby_module_name`, so they can
never drift apart (the ``utils.csharp.csharp_namespace`` precedent —
before #373 the spec described ``package_name.capitalize()`` while
the lib file declared a per-word-capitalized module, a guaranteed
``NameError`` in the generated project).

The pinned gem versions live in ``reference/manifests/ruby``: a real
Gemfile and the lockfile resolved from it.
"""

from __future__ import annotations

import re

from start_green_stay_green.utils.manifests import read_manifest
from start_green_stay_green.utils.naming import pascal_case

# Characters that split a package name into module-name words.
_SEPARATORS = re.compile(r"[^a-zA-Z0-9]+")


def ruby_module_name(package_name: str) -> str:
    """Derive a valid CamelCase Ruby module name from a package name.

    Separator characters (hyphens, dots, anything not alphanumeric) are
    normalized to underscores and the result runs through the shared
    :func:`~start_green_stay_green.utils.naming.pascal_case` helper
    (``wrist_ledger`` -> ``WristLedger``). On top of that, Ruby's
    constant rules apply: a constant must start with an uppercase
    letter, so a name that would start with a digit gains an ``App``
    prefix, and a name with no usable characters falls back to ``App``.

    Args:
        package_name: The project's package identifier (e.g.
            ``wrist_ledger`` or ``wrist-ledger``).

    Returns:
        A CamelCase module name such as ``WristLedger``.
    """
    module_name = pascal_case(_SEPARATORS.sub("_", package_name))
    if not module_name:
        return "App"
    if module_name[0].isdigit():
        return f"App{module_name}"
    return module_name


def ruby_gemfile() -> str:
    """Return the canonical Gemfile for the generated Ruby scaffold.

    Shared by the structure and dependencies generators so the two emit an
    identical manifest from one source of truth. The file lives beside its
    ``Gemfile.lock`` in ``reference/manifests/ruby``.

    Returns:
        Content for the generated ``Gemfile``.
    """
    return read_manifest("ruby", "Gemfile")
