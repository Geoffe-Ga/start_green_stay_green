"""Unit tests for Structure Generator."""

import ast
from pathlib import Path
import tempfile

from defusedxml import ElementTree as DefusedElementTree
import pytest

from start_green_stay_green.generators.base import SUPPORTED_LANGUAGES
from start_green_stay_green.generators.structure import StructureConfig
from start_green_stay_green.generators.structure import StructureGenerator
from start_green_stay_green.generators.tests_gen import (
    TestsConfig as StarterTestsConfig,
)
from start_green_stay_green.generators.tests_gen import (
    TestsGenerator as StarterTestsGenerator,
)
from start_green_stay_green.utils.cpp import tizen_app_id
from start_green_stay_green.utils.file_writer import FileWriter
from start_green_stay_green.utils.ruby import ruby_module_name
from start_green_stay_green.utils.swift import package_swift

# Expected source directories per language
EXPECTED_SOURCE_DIRS: dict[str, str] = {
    "python": "test_project",
    "typescript": "src",
    "go": "cmd",
    "rust": "src",
    "java": "src",
    "csharp": "src",
    "ruby": "lib",
    "swift": "Sources",
    "kotlin": "app",
    "cpp": "src",
}

# Expected entry point files per language
EXPECTED_ENTRY_POINTS: dict[str, str] = {
    "python": "test_project/main.py",
    "typescript": "src/index.ts",
    "go": "cmd/test_project/main.go",
    "rust": "src/main.rs",
    "java": "app/src/main/java/com/example/testproject/MainActivity.java",
    "csharp": "src/Program.cs",
    "ruby": "lib/test_project.rb",
    "swift": "Sources/test_project/TestProjectApp.swift",
    "kotlin": "app/src/main/kotlin/com/example/testproject/MainActivity.kt",
    "cpp": "src/main.cpp",
}


# Expected config files per language
EXPECTED_CONFIG_FILES: dict[str, list[str]] = {
    "python": [],
    "typescript": [
        "tsconfig.json",
        "eslint.config.mjs",
        ".prettierrc",
        "jest.config.js",
        ".prettierignore",
    ],
    "go": ["go.mod"],
    "rust": ["Cargo.toml"],
    # The Maven manifest (pom.xml) is owned by DependenciesGenerator for
    # java (#366); the structure scaffold ships only sources and the
    # Android manifest/layout XML.
    "java": [],
    "csharp": [],
    "ruby": ["Gemfile"],
    "swift": ["Package.swift"],
    # Gradle manifests are owned by DependenciesGenerator for kotlin.
    "kotlin": [],
    # CMake/Conan manifests are owned by DependenciesGenerator for cpp;
    # tizen-manifest.xml is part of the structure scaffold.
    "cpp": ["tizen-manifest.xml"],
}


class TestStructureGeneratorInitialization:
    """Test StructureGenerator initialization and basic instantiation."""

    def test_generator_can_be_instantiated(self) -> None:
        """Test StructureGenerator can be created with config."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            assert generator is not None
            assert isinstance(generator, StructureGenerator)

    def test_generator_has_generate_method(self) -> None:
        """Test generator has generate method."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            assert hasattr(generator, "generate")
            assert callable(generator.generate)


class TestStructureGeneration:
    """Test project structure generation."""

    def test_generate_creates_source_directory(self) -> None:
        """Test generate creates source directory with package name."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            generator.generate()

            # Should create package directory
            package_dir = Path(tmpdir) / "test_project"
            assert package_dir.exists()
            assert package_dir.is_dir()

    def test_generate_creates_init_file(self) -> None:
        """Test generate creates __init__.py in package directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "test_project/__init__.py" in files
            init_path = files["test_project/__init__.py"]
            assert init_path.exists()
            assert init_path.is_file()

    def test_generate_creates_main_file(self) -> None:
        """Test generate creates main.py with Hello World."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "test_project/main.py" in files
            main_path = files["test_project/main.py"]
            assert main_path.exists()
            assert main_path.is_file()

    def test_init_has_version(self) -> None:
        """Test __init__.py contains version."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            init_path = files["test_project/__init__.py"]
            content = init_path.read_text()

            assert "__version__" in content
            assert "0.1.0" in content

    def test_init_has_docstring(self) -> None:
        """Test __init__.py contains package docstring."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            init_path = files["test_project/__init__.py"]
            content = init_path.read_text()

            # Should have triple-quoted docstring
            assert '"""' in content

    def test_main_has_hello_world_function(self) -> None:
        """Test main.py contains a main() function."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            main_path = files["test_project/main.py"]
            content = main_path.read_text()

            assert "def main()" in content
            assert "print(" in content

    def test_main_has_if_name_main(self) -> None:
        """Test main.py has if __name__ == '__main__' guard."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            main_path = files["test_project/main.py"]
            content = main_path.read_text()

            assert 'if __name__ == "__main__"' in content
            assert "main()" in content

    def test_generated_files_are_valid_python(self) -> None:
        """Test generated files are syntactically valid Python."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="python",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            # Try to compile the generated files
            for file_path in files.values():
                if file_path.suffix == ".py":
                    content = file_path.read_text()
                    # Should compile without SyntaxError
                    ast.parse(content)


class TestStructureConfigValidation:
    """Test StructureConfig validation."""

    def test_config_requires_project_name(self) -> None:
        """Test config validates project_name is provided."""
        with pytest.raises((TypeError, ValueError)):
            StructureConfig(
                project_name="",  # Empty string
                language="python",
                package_name="test",
            )

    def test_config_requires_language(self) -> None:
        """Test config validates language is provided."""
        with pytest.raises((TypeError, ValueError)):
            StructureConfig(
                project_name="test",
                language="",  # Empty string
                package_name="test",
            )

    def test_config_requires_package_name(self) -> None:
        """Test config validates package_name is provided."""
        with pytest.raises((TypeError, ValueError)):
            StructureConfig(
                project_name="test",
                language="python",
                package_name="",  # Empty string
            )


class TestUnsupportedLanguage:
    """Test error handling for unsupported languages."""

    def test_unsupported_language_raises_error(self) -> None:
        """Test that unsupported language raises ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="brainfuck",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)

            with pytest.raises(ValueError, match="Unsupported language"):
                generator.generate()


class TestMultiLanguageStructure:
    """Test structure generation for all supported languages."""

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_generate_creates_source_directory(self, lang: str) -> None:
        """Test generate creates source directory for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert files, f"No files generated for {lang}"
            # All generated files should exist
            for key, path in files.items():
                assert path.exists(), f"File {key} missing for {lang}"

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_generate_creates_entry_point(self, lang: str) -> None:
        """Test generate creates an entry point file for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            expected_entry = EXPECTED_ENTRY_POINTS[lang]
            assert expected_entry in files, (
                f"Entry point {expected_entry} not in files for {lang}: "
                f"{list(files.keys())}"
            )
            entry_path = files[expected_entry]
            assert entry_path.exists()
            content = entry_path.read_text()
            assert len(content) > 0, f"Entry point empty for {lang}"
            # Should contain hello/print message (or assemble it via the
            # scaffold's greet()/greeting() pure-logic function).
            assert (
                "hello" in content.lower()
                or "print" in content.lower()
                or "fmt" in content.lower()
                or "greet" in content.lower()
            )

    @pytest.mark.parametrize("lang", SUPPORTED_LANGUAGES)
    def test_generate_creates_expected_source_dir(self, lang: str) -> None:
        """Test generate creates the expected source directory for each language."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            generator.generate()

            expected_dir = EXPECTED_SOURCE_DIRS[lang]
            source_dir = Path(tmpdir) / expected_dir
            assert (
                source_dir.exists()
            ), f"Source dir '{expected_dir}' not created for {lang}"

    @pytest.mark.parametrize(
        ("lang", "config_files"),
        [
            (lang, files)
            for lang, files in EXPECTED_CONFIG_FILES.items()
            if files  # Only test languages with config files
        ],
    )
    def test_generate_creates_config_files(
        self, lang: str, config_files: list[str]
    ) -> None:
        """Test generate creates language-specific config files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language=lang,
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            for config_file in config_files:
                assert config_file in files, (
                    f"Config file {config_file} not in files for {lang}: "
                    f"{list(files.keys())}"
                )
                assert files[config_file].exists()

    def test_typescript_creates_tsconfig(self) -> None:
        """Test TypeScript generates tsconfig.json."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "tsconfig.json" in files
            content = files["tsconfig.json"].read_text()
            assert "compilerOptions" in content

    def test_go_creates_go_mod(self) -> None:
        """Test Go generates go.mod."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="go",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "go.mod" in files
            content = files["go.mod"].read_text()
            assert "module" in content
            assert "go " in content

    def test_rust_creates_cargo_toml(self) -> None:
        """Test Rust generates Cargo.toml."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="rust",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "Cargo.toml" in files
            content = files["Cargo.toml"].read_text()
            assert "[package]" in content
            assert "test-project" in content

    def test_java_creates_pure_logic_greeting(self) -> None:
        """Java generates the Maven-buildable pure-logic Greeting class."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            key = "src/main/java/com/example/testproject/Greeting.java"
            assert key in files
            content = files[key].read_text()
            assert "package com.example.testproject;" in content
            assert 'return "Hello from " + projectName + "!";' in content

    def test_csharp_creates_program_cs(self) -> None:
        """Test C# generates Program.cs source file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="csharp",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "src/Program.cs" in files
            content = files["src/Program.cs"].read_text()
            assert "Hello from" in content

    def test_csharp_program_uses_shared_pascal_case_namespace(self) -> None:
        """Program.cs derives its namespace from the shared helper (#370).

        The structure, tests, and architecture generators must all
        agree on the PascalCase root namespace (the C# convention) or
        the scaffolded xUnit test and the NetArchTest template cannot
        resolve ``Program``.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="csharp",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["src/Program.cs"].read_text()
            assert "namespace TestProject" in content
            assert "namespace test_project" not in content

    def test_csharp_program_main_is_public(self) -> None:
        """Program.Main is public so the scaffolded xUnit test can call it.

        The generated tests/MainTests.cs invokes ``Program.Main(...)``
        directly; an implicitly private Main would be a guaranteed
        compile error in the generated project (#370).
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="csharp",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["src/Program.cs"].read_text()
            assert "public static void Main" in content

    def test_ruby_creates_gemfile(self) -> None:
        """Test Ruby generates Gemfile."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="ruby",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "Gemfile" in files
            content = files["Gemfile"].read_text()
            assert "source" in content

    def test_ruby_lib_module_uses_shared_naming_helper(self) -> None:
        """The lib module declares the ruby_module_name constant (#373).

        The RSpec scaffold describes the same constant via the shared
        helper, so the two can never drift apart (the pre-#373 drift —
        per-word capitalization here, ``capitalize()`` in the spec —
        was a guaranteed NameError in the generated project).
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="ruby",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["lib/test_project.rb"].read_text()
            assert f"module {ruby_module_name('test_project')}" in content
            assert "def self.hello" in content

    def test_ruby_lib_module_carries_documentation_comment(self) -> None:
        """The module has a doc comment so Style/Documentation passes.

        RuboCop's Style/Documentation cop (on by default, and the
        generated .rubocop.yml keeps it on) requires a comment above
        top-level module definitions; the scaffold must be green out
        of the box (#373).
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="ruby",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            lines = files["lib/test_project.rb"].read_text().splitlines()
            module_index = next(
                i for i, line in enumerate(lines) if line.startswith("module ")
            )
            assert lines[module_index - 1].startswith("#")

    @pytest.mark.parametrize("own_manifest", [True, False])
    def test_rust_lockfile_only_joins_the_generated_manifest(
        self, tmp_path: Path, *, own_manifest: bool
    ) -> None:
        """A lockfile for another manifest would fail every `--locked` gate."""
        config = StructureConfig(
            project_name="demo", language="rust", package_name="demo"
        )
        writer = FileWriter(project_root=tmp_path)
        manifest = '[package]\nname = "mine"\nversion = "2.0.0"\n'
        if own_manifest:
            (tmp_path / "Cargo.toml").write_text(manifest, encoding="utf-8")

        StructureGenerator(tmp_path, config, file_writer=writer).generate()

        assert (tmp_path / "Cargo.lock").exists() is not own_manifest
        kept = (tmp_path / "Cargo.toml").read_text(encoding="utf-8")
        assert (kept == manifest) is own_manifest

    def test_rust_program_gains_no_starter_files(self, tmp_path: Path) -> None:
        """The starter test would run a program that never says hello."""
        (tmp_path / "src").mkdir()
        program = 'fn main() {\n    println!("3 widgets");\n}\n'
        (tmp_path / "src/main.rs").write_text(program, encoding="utf-8")
        writer = FileWriter(project_root=tmp_path)
        structure = StructureConfig("demo", language="rust", package_name="demo")
        starter = StarterTestsConfig("demo", language="rust", package_name="demo")

        StructureGenerator(tmp_path, structure, file_writer=writer).generate()
        StarterTestsGenerator(tmp_path, starter, file_writer=writer).generate()

        assert (tmp_path / "src/main.rs").read_text(encoding="utf-8") == program
        assert not (tmp_path / "src/lib.rs").exists()
        assert not (tmp_path / "tests/integration_test.rs").exists()

    @pytest.mark.parametrize("force", [True, False])
    def test_rust_starter_program_keeps_its_library_and_test(
        self, tmp_path: Path, *, force: bool
    ) -> None:
        """An earlier release's starter, or --force, gets the whole set."""
        (tmp_path / "src").mkdir()
        program = "fn main() {}\n" if force else '// prints "Hello from demo!"\n'
        (tmp_path / "src/main.rs").write_text(program, encoding="utf-8")
        writer = FileWriter(project_root=tmp_path, force=force)
        structure = StructureConfig("demo", language="rust", package_name="demo")
        starter = StarterTestsConfig("demo", language="rust", package_name="demo")

        StructureGenerator(tmp_path, structure, file_writer=writer).generate()
        StarterTestsGenerator(tmp_path, starter, file_writer=writer).generate()

        assert (tmp_path / "src/lib.rs").exists()
        assert (tmp_path / "tests/integration_test.rs").exists()

    def test_rust_library_crate_gains_no_program(self, tmp_path: Path) -> None:
        """The generated main.rs calls a function that only our lib.rs has."""
        config = StructureConfig(
            project_name="demo", language="rust", package_name="demo"
        )
        (tmp_path / "src").mkdir()
        (tmp_path / "src/lib.rs").write_text("// my own code\n", encoding="utf-8")
        writer = FileWriter(project_root=tmp_path)

        StructureGenerator(tmp_path, config, file_writer=writer).generate()

        assert not (tmp_path / "src/main.rs").exists()

    def test_rust_lockfile_returns_with_a_forced_manifest(self, tmp_path: Path) -> None:
        """--force replaces the manifest, so the lockfile must come with it."""
        config = StructureConfig(
            project_name="demo", language="rust", package_name="demo"
        )
        (tmp_path / "Cargo.toml").write_text("[package]\n", encoding="utf-8")
        writer = FileWriter(project_root=tmp_path, force=True)

        StructureGenerator(tmp_path, config, file_writer=writer).generate()

        assert 'name = "demo"' in (tmp_path / "Cargo.lock").read_text(encoding="utf-8")

    def test_swift_creates_package_swift(self) -> None:
        """Test Swift generates an SPM Package.swift manifest."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "Package.swift" in files
            content = files["Package.swift"].read_text()
            assert "swift-tools-version" in content
            assert "PackageDescription" in content

    def test_swift_package_swift_has_no_library_product(self) -> None:
        """A watchOS app target is not a library, so no products block is emitted."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["Package.swift"].read_text()
            assert ".library" not in content
            assert "products:" not in content

    def test_swift_package_swift_uses_shared_helper(self) -> None:
        """Structure generator delegates manifest rendering to the shared helper."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["Package.swift"].read_text()
            assert content == package_swift("test_project")

    def test_swift_app_name_is_legal_for_digit_leading_names(
        self, tmp_path: Path
    ) -> None:
        """A Swift type can't start with a digit, so it gains a prefix (#557)."""
        config = StructureConfig(
            project_name="123proj", language="swift", package_name="123proj"
        )

        files = StructureGenerator(tmp_path, config).generate()

        app = files["Sources/app_123proj/App123projApp.swift"].read_text()
        assert "struct App123projApp: App {" in app

    def test_swift_creates_watchos_app_entry(self) -> None:
        """Test Swift generates a SwiftUI App entry point for watchOS."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            app_key = "Sources/test_project/TestProjectApp.swift"
            assert app_key in files
            content = files[app_key].read_text()
            # watchOS app uses SwiftUI's @main App + WatchKit integration
            assert "@main" in content
            assert "import SwiftUI" in content
            assert "App" in content

    def test_swift_app_entry_point_is_watchos_only(self) -> None:
        """@main is gated to watchOS so `swift test` can link on macOS.

        SwiftPM links the package's test runner *executable* on the host
        platform, and a second entry point in the app target collides
        with the runner's `main` symbol (duplicate `_main` link error,
        verified empirically for Issue #353). Gating @main behind
        `#if os(watchOS)` keeps the watchOS entry point intact while the
        macOS test host builds the type as plain, testable code.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["Sources/test_project/TestProjectApp.swift"].read_text()
            assert "#if os(watchOS)\n@main\n#endif" in content

    def test_swift_creates_content_view(self) -> None:
        """Test Swift generates a SwiftUI ContentView with the greeting."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="swift",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            view_key = "Sources/test_project/ContentView.swift"
            assert view_key in files
            content = files[view_key].read_text()
            assert "import SwiftUI" in content
            assert "View" in content
            assert "Hello from test-project!" in content


class TestKotlinStructure:
    """Test Kotlin Wear OS structure generation (#356)."""

    def test_kotlin_creates_android_manifest(self) -> None:
        """Kotlin generates an AndroidManifest.xml for the app module."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            manifest_key = "app/src/main/AndroidManifest.xml"
            assert manifest_key in files
            content = files[manifest_key].read_text()
            assert "<manifest" in content
            assert "MainActivity" in content

    def test_kotlin_manifest_declares_wear_device_profile(self) -> None:
        """The manifest requires the watch hardware feature (Wear OS)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            assert (
                '<uses-feature android:name="android.hardware.type.watch" />' in content
            )

    def test_kotlin_manifest_declares_standalone_wear_app(self) -> None:
        """The manifest marks the app standalone (no phone companion)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            assert "com.google.android.wearable.standalone" in content
            assert 'android:value="true"' in content

    def test_kotlin_manifest_is_well_formed_xml(self) -> None:
        """The generated AndroidManifest.xml parses as XML."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            root = DefusedElementTree.fromstring(content)
            assert root.tag == "manifest"

    def test_kotlin_creates_compose_main_activity(self) -> None:
        """Kotlin generates a Compose-for-Wear-OS MainActivity."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            key = "app/src/main/kotlin/com/example/testproject/MainActivity.kt"
            assert key in files
            content = files[key].read_text()
            assert "package com.example.testproject" in content
            assert "import androidx.wear.compose.material.Text" in content
            assert "class MainActivity : ComponentActivity()" in content
            assert "setContent" in content

    def test_kotlin_main_activity_builds_greeting_from_project_name(self) -> None:
        """The greeting is assembled via a testable top-level function."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            key = "app/src/main/kotlin/com/example/testproject/Greeting.kt"
            content = files[key].read_text()
            assert 'fun greeting(projectName: String): String = "Hello from ' in content
            screen = files[key.replace("Greeting.kt", "MainActivity.kt")].read_text()
            assert 'greeting("test-project")' in screen

    def test_kotlin_does_not_write_gradle_manifests(self) -> None:
        """Gradle manifests belong to DependenciesGenerator, not structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="kotlin",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            assert "settings.gradle.kts" not in files
            assert "build.gradle.kts" not in files
            assert "app/build.gradle.kts" not in files


class TestJavaStructure:
    """Test the Java legacy Android Wear structure generation (#366)."""

    def test_java_creates_android_manifest(self) -> None:
        """Java generates an AndroidManifest.xml for the app module."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            manifest_key = "app/src/main/AndroidManifest.xml"
            assert manifest_key in files
            content = files[manifest_key].read_text()
            assert "<manifest" in content
            assert "MainActivity" in content

    def test_java_manifest_declares_wear_device_profile(self) -> None:
        """The manifest requires the watch hardware feature (Wear OS)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            assert (
                '<uses-feature android:name="android.hardware.type.watch" />' in content
            )

    def test_java_manifest_declares_standalone_wear_app(self) -> None:
        """The manifest marks the app standalone (no phone companion)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            assert "com.google.android.wearable.standalone" in content
            assert 'android:value="true"' in content

    def test_java_manifest_declares_package_application_id(self) -> None:
        """The manifest carries the sanitized package as application ID.

        Unlike the Kotlin scaffold there are no Gradle manifests for the
        Java app module, so the manifest is the single home of the ID.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="wrist-timer",
                language="java",
                package_name="wrist-timer",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            root = DefusedElementTree.fromstring(content)
            assert root.tag == "manifest"
            assert root.get("package") == "com.example.wristtimer"

    def test_java_manifest_is_well_formed_xml(self) -> None:
        """The generated AndroidManifest.xml parses as XML."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files["app/src/main/AndroidManifest.xml"].read_text()
            root = DefusedElementTree.fromstring(content)
            assert root.tag == "manifest"

    def test_java_creates_wear_main_activity(self) -> None:
        """Java generates a legacy Wear MainActivity (no WearableActivity)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            key = "app/src/main/java/com/example/testproject/MainActivity.java"
            assert key in files
            content = files[key].read_text()
            assert "package com.example.testproject;" in content
            assert "public class MainActivity extends Activity" in content
            assert "setContentView(R.layout.activity_main);" in content
            assert 'final String project = "test-project";' in content
            assert "Greeting.greet(project)" in content
            assert "extends WearableActivity" not in content

    def test_java_main_activity_documents_two_builds_split(self) -> None:
        """MainActivity discloses that the APK build is Android tooling's."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            key = "app/src/main/java/com/example/testproject/MainActivity.java"
            content = files[key].read_text()
            assert "Android Studio" in content
            assert "Maven" in content

    def test_java_creates_box_inset_layout(self) -> None:
        """The layout XML roots at androidx.wear.widget.BoxInsetLayout."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            key = "app/src/main/res/layout/activity_main.xml"
            assert key in files
            content = files[key].read_text()
            root = DefusedElementTree.fromstring(content)
            assert root.tag == "androidx.wear.widget.BoxInsetLayout"
            assert 'android:id="@+id/greeting"' in content
            assert 'app:boxedEdges="all"' in content

    def test_java_pure_logic_unit_is_android_free(self) -> None:
        """Greeting.java has no Android imports (Maven-buildable)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            content = files[
                "src/main/java/com/example/testproject/Greeting.java"
            ].read_text()
            assert "import android" not in content
            assert "public final class Greeting" in content
            assert 'return "Hello from " + projectName + "!";' in content

    def test_java_does_not_write_maven_manifest(self) -> None:
        """pom.xml belongs to DependenciesGenerator, not structure (#366)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="java",
                package_name="test_project",
            )
            files = StructureGenerator(Path(tmpdir), config).generate()

            assert "pom.xml" not in files
            assert not (Path(tmpdir) / "pom.xml").exists()


class TestCppStructure:
    """Test C/C++ Tizen native watch-app structure generation (#361)."""

    @staticmethod
    def _generate(tmpdir: str) -> dict[str, Path]:
        """Run the structure generator for a cpp test project.

        Args:
            tmpdir: Directory to generate into.

        Returns:
            Mapping of generated relative keys to file paths.
        """
        config = StructureConfig(
            project_name="test-project",
            language="cpp",
            package_name="test_project",
        )
        return StructureGenerator(Path(tmpdir), config).generate()

    def test_cpp_creates_tizen_manifest(self) -> None:
        """cpp generates a tizen-manifest.xml at the project root."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            assert "tizen-manifest.xml" in files
            content = files["tizen-manifest.xml"].read_text()
            assert "<manifest" in content
            assert "watch-application" in content

    def test_cpp_manifest_is_well_formed_xml(self) -> None:
        """The generated tizen-manifest.xml parses as XML."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["tizen-manifest.xml"].read_text()
            root = DefusedElementTree.fromstring(content)
            assert root.tag == "{http://tizen.org/ns/packages}manifest"

    def test_cpp_manifest_declares_wearable_profile(self) -> None:
        """The manifest targets the wearable profile (Galaxy Watch)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["tizen-manifest.xml"].read_text()
            assert '<profile name="wearable" />' in content
            assert (
                '<feature name="http://tizen.org/feature/watch_app">true</feature>'
                in content
            )

    def test_cpp_manifest_uses_shared_app_id_helper(self) -> None:
        """The app ID comes from the shared tizen_app_id helper."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["tizen-manifest.xml"].read_text()
            assert tizen_app_id("test_project") in content
            assert 'package="org.example.testproject"' in content

    def test_cpp_manifest_documents_missing_icon_binary(self) -> None:
        """Icon binaries are never generated; the manifest discloses it."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["tizen-manifest.xml"].read_text()
            assert "NOT generated" in content
            assert "<icon>test_project.png</icon>" in content

    def test_cpp_creates_watch_app_entry_point(self) -> None:
        """src/main.cpp uses the Tizen watch_app lifecycle with EFL."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            assert "src/main.cpp" in files
            content = files["src/main.cpp"].read_text()
            assert "#include <watch_app.h>" in content
            assert "#include <watch_app_efl.h>" in content
            assert "#include <Elementary.h>" in content
            assert "watch_app_main(argc, argv, &callbacks, &ad)" in content

    def test_cpp_main_documents_tizen_studio_requirement(self) -> None:
        """main.cpp discloses that it builds via Tizen Studio, not CMake."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["src/main.cpp"].read_text()
            assert "Tizen Studio" in content
            assert "NOT by the plain CMake build" in content

    def test_cpp_creates_pure_logic_translation_unit(self) -> None:
        """format_greeting lives in its own Tizen-free translation unit."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            assert "inc/greeting.h" in files
            assert "src/greeting.cpp" in files
            header = files["inc/greeting.h"].read_text()
            impl = files["src/greeting.cpp"].read_text()
            assert "namespace test_project {" in header
            assert "std::string format_greeting(const std::string" in header
            assert '"Hello from " + project_name + "!"' in impl
            assert "watch_app" not in header
            assert "watch_app" not in impl

    def test_cpp_main_calls_format_greeting_with_project_name(self) -> None:
        """The watch UI text is assembled by the testable pure function."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            content = files["src/main.cpp"].read_text()
            assert "using test_project::format_greeting;" in content
            assert 'const std::string project = "test-project";' in content
            assert "format_greeting(project)" in content

    def test_cpp_creates_resource_placeholder_notes(self) -> None:
        """res/ and shared/res/ carry notes instead of binary assets."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            assert "res/README.md" in files
            assert "shared/res/README.md" in files
            icon_note = files["shared/res/README.md"].read_text()
            assert "test_project.png" in icon_note
            assert "NOT generated" in icon_note

    def test_cpp_does_not_write_build_manifests(self) -> None:
        """CMake/Conan manifests belong to DependenciesGenerator."""
        with tempfile.TemporaryDirectory() as tmpdir:
            files = self._generate(tmpdir)

            assert "CMakeLists.txt" not in files
            assert "conanfile.txt" not in files


class TestTypeScriptConfigGeneration:
    """Test TypeScript config file generation."""

    def test_typescript_creates_eslintrc(self) -> None:
        """Test TypeScript generates .eslintrc.js."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "eslint.config.mjs" in files
            assert files["eslint.config.mjs"].exists()

    def test_eslint_config_covers_typescript(self) -> None:
        """ESLint must match .ts files: it skips them unless told to."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["eslint.config.mjs"].read_text()
            assert 'files: ["**/*.ts"]' in content
            assert "tseslint.configs.recommended" in content
            assert 'complexity: ["error", 10]' in content

    def test_eslint_config_ignores_build_output(self) -> None:
        """Build output is skipped (ESLint ignores node_modules itself)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["eslint.config.mjs"].read_text()
            assert "dist/" in content
            assert "coverage/" in content

    def test_typescript_creates_prettierrc(self) -> None:
        """Test TypeScript generates .prettierrc."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert ".prettierrc" in files
            assert files[".prettierrc"].exists()

    def test_prettierrc_has_formatting_options(self) -> None:
        """Test .prettierrc contains formatting options."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files[".prettierrc"].read_text()
            assert "semi" in content
            assert "trailingComma" in content
            assert "printWidth" in content
            assert "tabWidth" in content

    def test_typescript_creates_jest_config(self) -> None:
        """Test TypeScript generates jest.config.js."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert "jest.config.js" in files
            assert files["jest.config.js"].exists()

    def test_jest_config_uses_ts_jest_preset(self) -> None:
        """Test jest.config.js uses ts-jest preset."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["jest.config.js"].read_text()
            assert "ts-jest" in content
            assert "node" in content

    def test_jest_config_has_coverage_thresholds(self) -> None:
        """Test jest.config.js has 90% coverage thresholds."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["jest.config.js"].read_text()
            assert "coverageThreshold" in content
            assert "90" in content

    def test_jest_config_excludes_declaration_files(self) -> None:
        """Test jest.config.js excludes .d.ts files from coverage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["jest.config.js"].read_text()
            assert ".d.ts" in content

    def test_typescript_creates_prettierignore(self) -> None:
        """Test TypeScript generates .prettierignore."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            assert ".prettierignore" in files
            assert files[".prettierignore"].exists()

    def test_prettierignore_excludes_claude_directory(self) -> None:
        """Test .prettierignore excludes .claude directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files[".prettierignore"].read_text()
            assert ".claude" in content
            assert "dist" in content
            assert "node_modules" in content

    def test_prettierignore_comprehensive_non_code_exclusions(self) -> None:
        """Test .prettierignore excludes all non-code files that cause warnings.

        A freshly scaffolded project must pass `./scripts/check-all.sh` with
        zero Prettier warnings. This requires excluding Markdown, YAML, shell
        scripts, and CI directories from Prettier's scope. This single
        comprehensive test replaces per-entry duplicates (DRY, CLAUDE.md
        principle 2).
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files[".prettierignore"].read_text()
            required_entries = [
                "dist",
                "node_modules",
                "coverage",
                ".claude",
                "*.md",
                "*.yaml",
                "*.yml",
                ".github/",
                "scripts/",
            ]
            for entry in required_entries:
                assert entry in content, (
                    f".prettierignore missing '{entry}' - "
                    f"will cause Prettier warnings on generated projects"
                )

    @staticmethod
    def _collect_code_indents(content: str) -> list[int]:
        """Return indent widths of non-JSDoc indented code lines.

        JSDoc continuation lines (`  *` or ` *`) are skipped because they're
        part of a ``/** ... */`` block where the `*` column is offset by one.
        """
        indents: list[int] = []
        for line in content.split("\n"):
            if not line or line[0] != " ":
                continue
            if line.lstrip().startswith("*"):
                continue
            stripped = line.lstrip(" ")
            indents.append(len(line) - len(stripped))
        return indents

    def _assert_two_space_indent(self, content: str, filename: str) -> None:
        """Assert content uses exactly 2-space Prettier indentation.

        A file is Prettier-conformant (``tabWidth: 2``) only if the smallest
        non-zero indent is exactly 2. ``indent_len % 2 == 0`` alone would pass
        4-space indented code, silently accepting the bug this test exists to
        prevent. This is a necessary (not sufficient) condition; a true e2e
        check against Prettier is tracked separately.
        """
        indents = self._collect_code_indents(content)
        assert indents, f"{filename}: expected at least one indented code line"
        assert min(indents) == 2, (
            f"{filename}: base indent must be 2 (Prettier tabWidth=2), "
            f"got {min(indents)}. All indents: {sorted(set(indents))}"
        )
        for indent_len in indents:
            assert (
                indent_len % 2 == 0
            ), f"{filename}: expected multiple of 2, got {indent_len}"

    def test_typescript_eslintrc_is_prettier_conformant(self) -> None:
        """Test generated .eslintrc.js conforms to Prettier config.

        The .prettierrc specifies semi: true, trailingComma: "all", printWidth: 80,
        tabWidth: 2. These assertions are necessary-but-not-sufficient conditions
        for Prettier conformance; a full check requires invoking `npx prettier`.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["eslint.config.mjs"].read_text()
            self._assert_two_space_indent(content, "eslint.config.mjs")
            # Must end with newline
            assert content.endswith("\n")
            # Must use semicolons (semi: true) at end of statement
            assert content.rstrip().endswith(";")

    def test_typescript_jest_config_is_prettier_conformant(self) -> None:
        """Test generated jest.config.js conforms to Prettier config.

        Necessary-but-not-sufficient conditions for Prettier conformance:
        base 2-space indent, trailing newline, trailing semicolon.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["jest.config.js"].read_text()
            self._assert_two_space_indent(content, "jest.config.js")
            # Must end with newline
            assert content.endswith("\n")
            # Must use semicolons
            assert content.rstrip().endswith(";")

    def test_typescript_index_ts_is_prettier_conformant(self) -> None:
        """Test generated src/index.ts conforms to Prettier config.

        Must use 2-space indentation for code, double-quoted strings, and
        end with newline. JSDoc comment lines (starting with ' *') are
        excluded from indent check. This is a necessary (not sufficient)
        condition; a true Prettier run would be an e2e test beyond this
        unit suite.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            config = StructureConfig(
                project_name="test-project",
                language="typescript",
                package_name="test_project",
            )
            generator = StructureGenerator(Path(tmpdir), config)
            files = generator.generate()

            content = files["src/index.ts"].read_text()
            assert content.endswith("\n")
            self._assert_two_space_indent(content, "src/index.ts")
            # Prettier default: double-quoted strings (singleQuote not in
            # .prettierrc). These are template-locked regression guards.
            for line in content.split("\n"):
                stripped = line.lstrip()
                if stripped.startswith(("*", "//")):
                    continue
                assert line.count("'") < 2, (
                    f"src/index.ts must use double quotes (Prettier default), "
                    f"found single-quoted string: {line!r}"
                )
