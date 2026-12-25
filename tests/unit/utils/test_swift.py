"""Unit tests for the shared Swift Package.swift manifest helper."""

from __future__ import annotations

import pytest

from start_green_stay_green.utils.swift import package_swift
from start_green_stay_green.utils.swift import swift_module_name
from start_green_stay_green.utils.swift import swift_type_name


class TestPackageSwift:
    """Tests for :func:`package_swift`."""

    def test_renders_spm_manifest_header(self) -> None:
        """Manifest declares the SPM tools version and PackageDescription."""
        content = package_swift("test_project")
        assert content.startswith("// swift-tools-version:6.0")
        assert "import PackageDescription" in content

    def test_uses_pascal_case_package_name(self) -> None:
        """Package name is the PascalCase form of the identifier."""
        content = package_swift("my-cool-app")
        assert 'name: "MyCoolApp"' in content

    def test_targets_watchos_platform(self) -> None:
        """Scaffold targets the watchOS platform."""
        content = package_swift("test_project")
        assert ".watchOS(.v10)" in content

    def test_declares_macos_minimum_for_test_host(self) -> None:
        """Manifest declares a macOS minimum so `swift test` can compile.

        `swift test` builds the package for the macOS host. Without an
        explicit macOS platform entry SwiftPM falls back to the 10.13
        default, and the SwiftUI scaffold fails availability checks
        (SwiftUI needs 10.15+, the App protocol 11+). Verified
        empirically for Issue #353: the CI coverage gate can only pass
        with this minimum declared.
        """
        content = package_swift("test_project")
        assert ".macOS(.v14)" in content

    def test_declares_app_and_test_targets(self) -> None:
        """Both the app target and its test target are declared."""
        content = package_swift("test_project")
        assert '.target(name: "test_project")' in content
        assert 'name: "test_projectTests"' in content
        assert 'dependencies: ["test_project"]' in content

    def test_omits_library_product(self) -> None:
        """A watchOS app is not a distributable library: no products block."""
        content = package_swift("test_project")
        assert ".library" not in content
        assert "products:" not in content


class TestSwiftNames:
    """Names that end up in the generated Swift code must be legal there."""

    @pytest.mark.parametrize(
        ("package_name", "module", "type_name"),
        [
            ("wrist_timer", "wrist_timer", "WristTimer"),
            ("123_my_app", "app_123_my_app", "App123MyApp"),
            ("switch", "app_switch", "AppSwitch"),
        ],
    )
    def test_names_are_legal_identifiers(
        self, package_name: str, module: str, type_name: str
    ) -> None:
        """A leading digit or a keyword gains a prefix; other names don't."""
        assert swift_module_name(package_name) == module
        assert swift_type_name(package_name) == type_name

    def test_manifest_uses_the_legal_module_name(self) -> None:
        """The targets carry the name that the tests import."""
        content = package_swift("123_my_app")
        assert '.target(name: "app_123_my_app")' in content
        assert 'dependencies: ["app_123_my_app"]' in content
