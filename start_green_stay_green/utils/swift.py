"""Single source of truth for the generated Swift scaffold's manifest and configs.

The structure and dependency generators both render ``Package.swift`` from
here so they cannot drift apart. The scaffold is a watchOS SwiftUI
*application*, not a distributable library, so the manifest deliberately
omits a ``products:`` block.
"""

from __future__ import annotations

from start_green_stay_green.utils.naming import pascal_case

SWIFT_TOOLS_VERSION = "6.0"

# Swift keywords that cannot name a module.
_RESERVED_MODULE_NAMES = frozenset(
    ["actor", "as", "associatedtype", "async", "await", "break", "case", "catch", "class", "continue", "default", "defer", "deinit", "do", "else", "enum", "extension", "fallthrough", "false", "fileprivate", "for", "func", "guard", "if", "import", "in", "init", "inout", "internal", "is", "let", "nil", "open", "operator", "private", "protocol", "public", "repeat", "rethrows", "return", "self", "static", "struct", "subscript", "super", "switch", "throw", "throws", "true", "try", "typealias", "var", "where", "while"]
)

SWIFT_FORMAT_CONFIG = """\
{
  "version": 1,
  "indentConditionalCompilationBlocks": false,
  "indentation": {
    "spaces": 4
  },
  "lineLength": 120
}
"""


def swift_module_name(package_name: str) -> str:
    """Derive a target name that Swift code can import.

    Args:
        package_name: The project's package identifier.

    Returns:
        ``package_name``, prefixed with ``app_`` when it starts with a digit
        or is a Swift keyword.
    """
    if package_name[:1].isdigit() or package_name in _RESERVED_MODULE_NAMES:
        return f"app_{package_name}"
    return package_name


def swift_type_name(package_name: str) -> str:
    """Derive the UpperCamelCase prefix of the scaffold's type names.

    Args:
        package_name: The project's package identifier.

    Returns:
        A valid Swift type name such as ``WristTimer``.
    """
    return pascal_case(swift_module_name(package_name))


def package_swift(package_name: str) -> str:
    """Render the ``Package.swift`` manifest for the watchOS app scaffold.

    ``swift test`` builds for the macOS *host*, so the manifest also names a
    macOS minimum: SwiftPM's default predates SwiftUI and fails to compile.

    Args:
        package_name: The project's package identifier.

    Returns:
        The full contents of a ``Package.swift`` manifest declaring a
        watchOS app target and its XCTest test target.
    """
    module = swift_module_name(package_name)
    return f"""// swift-tools-version:{SWIFT_TOOLS_VERSION}
import PackageDescription

let package = Package(
    name: "{swift_type_name(package_name)}",
    platforms: [
        .watchOS(.v10),
        // `swift test` runs on the Mac, and SwiftUI needs a recent one.
        .macOS(.v14),
    ],
    targets: [
        .target(name: "{module}"),
        .testTarget(
            name: "{module}Tests",
            dependencies: ["{module}"]
        ),
    ]
)
"""
