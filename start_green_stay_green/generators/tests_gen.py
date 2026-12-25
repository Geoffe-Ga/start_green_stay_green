"""Tests directory generator.

Generates tests directory structure for target projects (tests/, tests/__init__.py,
tests/test_main.py with passing test).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from typing import TYPE_CHECKING

from start_green_stay_green.generators.base import BaseGenerator
from start_green_stay_green.generators.base import GenerationError
from start_green_stay_green.generators.base import validate_language
from start_green_stay_green.utils.cpp import cpp_identifier
from start_green_stay_green.utils.csharp import csharp_namespace
from start_green_stay_green.utils.java import android_package
from start_green_stay_green.utils.java import android_package_path
from start_green_stay_green.utils.kotlin import ROBOLECTRIC_SDK
from start_green_stay_green.utils.ruby import ruby_module_name
from start_green_stay_green.utils.swift import swift_module_name
from start_green_stay_green.utils.swift import swift_type_name
from start_green_stay_green.utils.typescript import prettier_call

if TYPE_CHECKING:
    from start_green_stay_green.utils.file_writer import FileWriter


@dataclass(frozen=True)
class TestsConfig:
    """Configuration for tests structure generation.

    Attributes:
        project_name: Name of the project (e.g., "my-project")
        language: Programming language (python, typescript, go, rust, etc.)
        package_name: Name of the main package/module (e.g., "my_project")
    """

    project_name: str
    language: str
    package_name: str

    def __post_init__(self) -> None:
        """Validate configuration after initialization.

        Raises:
            ValueError: If any required field is empty
        """
        if not self.project_name:
            msg = "Project name cannot be empty"
            raise ValueError(msg)
        if not self.language:
            msg = "Language cannot be empty"
            raise ValueError(msg)
        if not self.package_name:
            msg = "Package name cannot be empty"
            raise ValueError(msg)


class TestsGenerator(BaseGenerator):
    """Generate tests directory structure for target projects.

    This generator creates the tests directory structure (tests/, tests/__init__.py,
    tests/test_main.py) with a passing test for the Hello World code.

    All 10 supported languages (python, typescript, go, rust, java, csharp,
    ruby, swift, kotlin, cpp) are available at the generator level, and all
    of them run the full CLI pipeline (``sgsg init``): Kotlin graduated
    with #357/#358, C/C++ with #362/#363, Java with #366/#367, C# with
    #370, and Ruby with #373.

    Attributes:
        output_dir: Directory where tests structure will be created
        config: Configuration for tests generation
    """

    def __init__(
        self,
        output_dir: Path,
        config: TestsConfig,
        *,
        file_writer: FileWriter | None = None,
    ) -> None:
        """Initialize the Tests Generator.

        Args:
            output_dir: Directory where tests structure will be created
            config: TestsConfig with project settings
            file_writer: Optional FileWriter for additive behavior.
                If provided, existing files are skipped instead of overwritten.

        Raises:
            ValueError: If output_dir is invalid or language is unsupported
        """
        self.output_dir = Path(output_dir)
        self.config = config
        self._file_writer = file_writer
        self._validate_config()

    def _validate_config(self) -> None:
        """Validate configuration and ensure output directory exists.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.config.language:
            msg = "Language cannot be empty"
            raise ValueError(msg)

        if not self.config.package_name:
            msg = "Package name cannot be empty"
            raise ValueError(msg)

        if not self.config.project_name:
            msg = "Project name cannot be empty"
            raise ValueError(msg)

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self) -> dict[str, Any]:
        """Generate tests directory structure.

        Returns:
            Dictionary mapping file names to their generated file paths

        Raises:
            GenerationError: If generation fails
            ValueError: If configuration is invalid
        """
        # Validate language is supported
        validate_language(self.config.language)

        # Dispatch to language-specific generator
        generators = {
            "python": self._generate_python_tests,
            "typescript": self._generate_typescript_tests,
            "go": self._generate_go_tests,
            "rust": self._generate_rust_tests,
            "java": self._generate_java_tests,
            "csharp": self._generate_csharp_tests,
            "ruby": self._generate_ruby_tests,
            "swift": self._generate_swift_tests,
            "kotlin": self._generate_kotlin_tests,
            "cpp": self._generate_cpp_tests,
        }
        return generators[self.config.language]()

    def _generate_python_tests(self) -> dict[str, Path]:
        """Generate Python tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Create tests directory
        tests_dir = self.output_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        # Generate tests/__init__.py
        init_key = "tests/__init__.py"
        files[init_key] = self._write_file(
            tests_dir / "__init__.py",
            self._python_tests_init_py(),
        )

        # Generate tests/test_main.py
        test_main_key = "tests/test_main.py"
        files[test_main_key] = self._write_file(
            tests_dir / "test_main.py",
            self._python_test_main_py(),
        )

        return files

    def _write_file(self, file_path: Path, content: str) -> Path:
        """Write a test file to disk.

        If a FileWriter is configured, delegates to it for existence checking.
        Otherwise, writes directly (original behavior).

        Args:
            file_path: Path where file will be written
            content: Content to write to the file

        Returns:
            Path to the written file

        Raises:
            GenerationError: If file cannot be written
        """
        if self._file_writer is not None:
            self._file_writer.write_file(file_path, content)
            return file_path

        try:
            file_path.write_text(content, encoding="utf-8")
        except OSError as e:
            msg = f"Failed to write {file_path.name}: {e}"
            raise GenerationError(msg, cause=e) from e
        return file_path

    def _python_tests_init_py(self) -> str:
        """Generate Python tests/__init__.py content.

        Returns:
            Content for tests/__init__.py with package docstring
        """
        return f'"""Tests for {self.config.project_name}."""\n'

    def _python_test_main_py(self) -> str:
        """Generate Python test_main.py content.

        Checks the printed greeting, not just that ``main()`` returns, so
        the scaffold's own mutants don't survive.

        Returns:
            Content for test_main.py testing the Hello World main() function
        """
        return f'''"""Tests for {self.config.package_name}.main module."""

import runpy

import pytest

from {self.config.package_name} import main as app

GREETING = "Hello from {self.config.project_name}!\\n"


def test_main_prints_the_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    """The entry point says hello and nothing else."""
    app.main()

    assert capsys.readouterr().out == GREETING


def test_running_the_file_calls_main(capsys: pytest.CaptureFixture[str]) -> None:
    """Running main.py as a program does the same as calling main()."""
    runpy.run_path(app.__file__, run_name="__main__")

    assert capsys.readouterr().out == GREETING
'''

    def _generate_typescript_tests(self) -> dict[str, Path]:
        """Generate TypeScript tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Create tests directory
        tests_dir = self.output_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        # Generate tests/index.test.ts
        test_index_key = "tests/index.test.ts"
        files[test_index_key] = self._write_file(
            tests_dir / "index.test.ts",
            self._typescript_test_index_ts(),
        )

        return files

    def _typescript_test_index_ts(self) -> str:
        """Generate TypeScript index.test.ts content.

        Returns:
            Content for index.test.ts checking what running the entry
            point prints
        """
        expectation = prettier_call(
            "    ",
            "expect(log).toHaveBeenCalledWith",
            f'"Hello from {self.config.project_name}!"',
        )
        return f"""/**
 * Tests for {self.config.project_name} main entry point
 */

describe("main", () => {{
  it("prints the greeting", () => {{
    const log = jest.spyOn(console, "log").mockImplementation(() => undefined);

    jest.requireActual("../src/index");

    expect(log).toHaveBeenCalledTimes(1);
{expectation}
  }});
}});
"""

    def _has_starter_app(self, marker: str, *sources: str) -> bool:
        """Tell whether the project still holds the generated Hello World.

        The starter tests check the starter app, so they would fail in an
        existing project that has code of its own.

        Args:
            marker: Text that only the generated source holds.
            *sources: Where that source lives, relative to the project.

        Returns:
            True when a source holds ``marker``, or when none exists yet.
        """
        present = [
            path for source in sources if (path := self.output_dir / source).exists()
        ]
        return not present or any(
            marker in path.read_text(encoding="utf-8") for path in present
        )

    def _generate_go_tests(self) -> dict[str, Path]:
        """Generate Go tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}
        if not self._has_starter_app(
            f"Hello from {self.config.project_name}!",
            f"cmd/{self.config.package_name}/main.go",
        ):
            return files

        # Create cmd/{package_name} directory
        cmd_dir = self.output_dir / "cmd" / self.config.package_name
        cmd_dir.mkdir(parents=True, exist_ok=True)

        # Generate cmd/{package_name}/main_test.go
        test_main_key = f"cmd/{self.config.package_name}/main_test.go"
        files[test_main_key] = self._write_file(
            cmd_dir / "main_test.go",
            self._go_test_main_go(),
        )

        return files

    def _go_test_main_go(self) -> str:
        """Generate Go main_test.go content.

        An example test runs ``main`` itself and compares what it prints.

        Returns:
            Content for main_test.go
        """
        return f"""package main

func Example_main() {{
\tmain()
\t// Output: Hello from {self.config.project_name}!
}}
"""

    def _generate_rust_tests(self) -> dict[str, Path]:
        """Generate Rust tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}
        if not self._has_starter_app(
            f"Hello from {self.config.project_name}!", "src/lib.rs", "src/main.rs"
        ):
            return files

        # Create tests directory
        tests_dir = self.output_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        # Generate tests/integration_test.rs
        test_integration_key = "tests/integration_test.rs"
        files[test_integration_key] = self._write_file(
            tests_dir / "integration_test.rs",
            self._rust_test_integration_rs(),
        )

        return files

    def _rust_test_integration_rs(self) -> str:
        """Generate Rust tests/integration_test.rs content.

        The test runs the compiled program and compares what it prints, so
        ``main`` counts towards coverage.

        Returns:
            Content for integration_test.rs with #[test] attribute
        """
        return f"""//! Integration tests for {self.config.project_name}

use std::process::Command;

#[test]
fn prints_the_greeting() {{
    let output = Command::new(env!(concat!("CARGO_BIN_EXE_", env!("CARGO_PKG_NAME"))))
        .output()
        .expect("the program should start");

    let printed = String::from_utf8_lossy(&output.stdout);
    let expected = "Hello from {self.config.project_name}!";

    assert!(output.status.success());
    assert_eq!(printed.trim_end(), expected);
}}
"""

    def _generate_java_tests(self) -> dict[str, Path]:
        """Generate the Java JUnit 4 unit-test scaffold (#366).

        Creates ``src/test/java/<package>/GreetingTest.java``, a plain
        JVM JUnit 4 test run by Maven Surefire (``mvn test``) against the
        pure-logic ``Greeting`` class — no Android SDK, emulator, or
        Robolectric needed, so it runs on any host including the
        generated CI pipeline's runners.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        package_path = android_package_path(self.config.package_name)
        test_dir = self.output_dir / "src" / "test" / "java" / package_path
        test_dir.mkdir(parents=True, exist_ok=True)

        test_key = f"src/test/java/{package_path}/GreetingTest.java"
        files[test_key] = self._write_file(
            test_dir / "GreetingTest.java",
            self._java_greeting_test(),
        )

        return files

    def _java_greeting_test(self) -> str:
        """Generate the Java JUnit 4 test content.

        The generated test exercises real behavior rather than comparing
        two identical string literals: it calls the scaffold's
        ``Greeting.greet`` concatenation logic with both the project name
        and an arbitrary name, so the equality assertions verify the
        assembly logic.

        Returns:
            Content for the JUnit 4 test class file.
        """
        package = android_package(self.config.package_name)
        return f"""package {package};

import static org.junit.Assert.assertEquals;

import org.junit.Test;

/** Verifies the greeting assembly logic in {{@link Greeting}}. */
public class GreetingTest {{

  @Test
  public void greetingIsAssembledFromProjectName() {{
    // greet() concatenates its argument, so this checks real logic
    // rather than comparing two identical literals.
    final String project = "{self.config.project_name}";
    assertEquals("Hello from " + project + "!", Greeting.greet(project));
  }}

  @Test
  public void greetingReflectsAnArbitraryName() {{
    assertEquals("Hello from wear!", Greeting.greet("wear"));
  }}
}}
"""

    def _generate_csharp_tests(self) -> dict[str, Path]:
        """Generate C# tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Create tests directory
        tests_dir = self.output_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        # Generate tests/MainTests.cs
        test_main_key = "tests/MainTests.cs"
        files[test_main_key] = self._write_file(
            tests_dir / "MainTests.cs",
            self._csharp_test_main_cs(),
        )

        return files

    def _csharp_test_main_cs(self) -> str:
        """Generate C# MainTests.cs content.

        The namespace derives from the shared
        :func:`~start_green_stay_green.utils.csharp.csharp_namespace`
        helper — the same source the structure generator uses for
        ``Program.cs`` — so ``MainTests`` (in ``<Namespace>.Tests``)
        resolves ``Program`` (in ``<Namespace>``) through C#'s
        enclosing-namespace lookup without a using directive (#370).

        Returns:
            Content for MainTests.cs with xUnit [Fact] attribute
        """
        namespace = csharp_namespace(self.config.package_name)

        return f"""using Xunit;

namespace {namespace}.Tests
{{
    /// <summary>
    /// Tests for {self.config.project_name} main entry point
    /// </summary>
    public class MainTests
    {{
        [Fact]
        public void MainRuns_WithoutError()
        {{
            // Test that Main method exists and can be called
            // This verifies the Hello World entry point compiles correctly
            var exception = Record.Exception(() => Program.Main([]));

            Assert.Null(exception);
        }}

        [Fact]
        public void MainMethod_Exists()
        {{
            // Verify Main method exists in Program class
            var method = typeof(Program).GetMethod("Main");
            Assert.NotNull(method);
        }}
    }}
}}
"""

    def _generate_ruby_tests(self) -> dict[str, Path]:
        """Generate Ruby tests structure.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        # Create spec directory
        spec_dir = self.output_dir / "spec"
        spec_dir.mkdir(parents=True, exist_ok=True)

        # Generate spec/{package_name}_spec.rb
        test_spec_key = f"spec/{self.config.package_name}_spec.rb"
        files[test_spec_key] = self._write_file(
            spec_dir / f"{self.config.package_name}_spec.rb",
            self._ruby_test_spec_rb(),
        )

        # Generate spec/spec_helper.rb
        spec_helper_key = "spec/spec_helper.rb"
        files[spec_helper_key] = self._write_file(
            spec_dir / "spec_helper.rb",
            self._ruby_spec_helper_rb(),
        )

        return files

    def _ruby_test_spec_rb(self) -> str:
        """Generate Ruby spec file content.

        The described constant comes from the shared
        :func:`~start_green_stay_green.utils.ruby.ruby_module_name`
        helper, and the spec exercises ``.hello`` — the method the
        structure scaffold actually defines. Before #373 the spec
        described ``package_name.capitalize()`` (``My_project``) and
        called ``.main``, neither of which exists in the generated
        ``lib/`` file: a guaranteed ``NameError`` on first run.

        Returns:
            Content for {package_name}_spec.rb with RSpec test
        """
        module_name = ruby_module_name(self.config.package_name)
        return f"""# frozen_string_literal: true

require "spec_helper"
require_relative "../lib/{self.config.package_name}"

RSpec.describe {module_name} do
  describe ".hello" do
    it "runs without error" do
      # Test that the hello method exists and can be called.
      # This verifies the Hello World entry point works correctly.
      expect {{ described_class.hello }}.not_to raise_error
    end

    it "prints hello message" do
      # Capture stdout to verify the hello message.
      pattern = /Hello from {self.config.project_name}/
      expect {{ described_class.hello }}
        .to output(pattern).to_stdout
    end
  end
end
"""

    def _ruby_spec_helper_rb(self) -> str:
        """Generate Ruby spec_helper.rb content.

        ``spec_helper.rb`` is the single home of the >=90% SimpleCov
        line-coverage bound (#373, the manifest-owned precedent of the
        Kover/JaCoCo/Coverlet gates). The gate is activated by setting
        ``COVERAGE=true`` (``scripts/test.sh --coverage`` does this),
        so a plain ``bundle exec rspec`` stays a fast test run;
        SimpleCov's at_exit hook fails the rspec invocation directly
        when the bound is missed — no standalone-report no-op path.
        Nothing else (scripts, hooks, CI) restates the number.

        Returns:
            Content for spec_helper.rb with RSpec configuration
        """
        return f"""# frozen_string_literal: true

# RSpec configuration for {self.config.project_name}

# Coverage gate, activated by COVERAGE=true (scripts/test.sh --coverage
# and the CI workflow set it). This block is the SINGLE home of the
# >=90% line-coverage bound — scripts, hooks, and CI never restate the
# number. SimpleCov must start before the application code is loaded,
# which holds because every spec requires this helper first.
if ENV["COVERAGE"]
  require "simplecov"
  SimpleCov.start do
    add_filter "/spec/"
    minimum_coverage 90
  end
end

RSpec.configure do |config|
  # Use the expect syntax
  config.expect_with :rspec do |expectations|
    expectations.include_chain_clauses_in_custom_matcher_descriptions = true
  end

  # Use the new syntax for mocks
  config.mock_with :rspec do |mocks|
    mocks.verify_partial_doubles = true
  end

  # Enable color output
  config.color = true

  # Use the documentation formatter for detailed output
  config.default_formatter = "doc" if config.files_to_run.one?

  # Randomize test order
  config.order = :random
  Kernel.srand config.seed
end
"""

    def _generate_swift_tests(self) -> dict[str, Path]:
        """Generate Swift tests structure.

        Creates the SPM ``Tests/{package_name}Tests/`` directory with an
        XCTest test case verifying the watchOS Hello World view.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}
        module = swift_module_name(self.config.package_name)
        if not self._has_starter_app(
            "static let greeting", f"Sources/{module}/ContentView.swift"
        ):
            return files

        # Create Tests/{package_name}Tests directory per SPM convention
        test_target = f"{module}Tests"
        test_dir = self.output_dir / "Tests" / test_target
        test_dir.mkdir(parents=True, exist_ok=True)

        # Generate Tests/{package_name}Tests/{package_name}Tests.swift
        test_key = f"Tests/{test_target}/{test_target}.swift"
        files[test_key] = self._write_file(
            test_dir / f"{test_target}.swift",
            self._swift_test_swift(),
        )

        return files

    def _swift_test_swift(self) -> str:
        """Generate Swift XCTest content.

        The tests build the view and the app scene, so everything under
        ``Sources/`` counts towards coverage.

        Returns:
            Content for the XCTest test file with an XCTestCase subclass
        """
        type_name = swift_type_name(self.config.package_name)
        return f"""import XCTest

@testable import {swift_module_name(self.config.package_name)}

@MainActor
final class {type_name}Tests: XCTestCase {{
    func testGreetingNamesTheProject() {{
        XCTAssertEqual(ContentView.greeting, "Hello from {self.config.project_name}!")
    }}

    func testContentViewBuilds() {{
        XCTAssertNotNil(ContentView().body)
    }}

    func testAppSceneBuilds() {{
        XCTAssertNotNil({type_name}App().body)
    }}
}}
"""

    def _generate_kotlin_tests(self) -> dict[str, Path]:
        """Generate the Kotlin JUnit unit-test scaffold (#356).

        Creates two JVM tests under ``app/src/test/kotlin/<package>/``:
        ``GreetingTest.kt`` for the pure logic and ``MainActivityTest.kt``,
        which starts the real activity under Robolectric. Without the
        second one most of the app is untested and the >=90% coverage
        gate fails on a fresh project.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        package_path = android_package_path(self.config.package_name)
        test_dir = self.output_dir / "app" / "src" / "test" / "kotlin" / package_path
        test_dir.mkdir(parents=True, exist_ok=True)

        test_key = f"app/src/test/kotlin/{package_path}/GreetingTest.kt"
        files[test_key] = self._write_file(
            test_dir / "GreetingTest.kt",
            self._kotlin_greeting_test(),
        )

        ui_test_key = f"app/src/test/kotlin/{package_path}/MainActivityTest.kt"
        files[ui_test_key] = self._write_file(
            test_dir / "MainActivityTest.kt",
            self._kotlin_main_activity_test(),
        )

        return files

    def _kotlin_greeting_test(self) -> str:
        """Generate the Kotlin JUnit test content.

        The generated test exercises real behavior rather than comparing
        two identical string literals: it calls the scaffold's top-level
        ``greeting`` function (string interpolation in ``Greeting.kt``)
        with both the project name and an arbitrary name, so the equality
        assertions verify the interpolation logic.

        Returns:
            Content for the JUnit 4 test class file.
        """
        package = android_package(self.config.package_name)
        return f"""package {package}

import org.junit.Assert.assertEquals
import org.junit.Test

/** Verifies the greeting interpolation logic in Greeting.kt. */
class GreetingTest {{
    @Test
    fun greetingIsAssembledFromProjectName() {{
        // greeting() interpolates its argument, so this verifies real
        // logic rather than comparing two identical literals.
        val project = "{self.config.project_name}"
        assertEquals("Hello from " + project + "!", greeting(project))
    }}

    @Test
    fun greetingReflectsAnArbitraryName() {{
        assertEquals("Hello from wear!", greeting("wear"))
    }}
}}
"""

    def _kotlin_main_activity_test(self) -> str:
        """Generate the Robolectric test for the activity and its composable.

        Returns:
            Content for a JUnit 4 test that starts ``MainActivity`` on a
            simulated round watch and looks for the greeting on screen.
        """
        package = android_package(self.config.package_name)
        return f"""package {package}

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Starts the real activity on a simulated round watch. */
@RunWith(RobolectricTestRunner::class)
@Config(
    sdk = [{ROBOLECTRIC_SDK}],
    qualifiers = "w227dp-h227dp-small-notlong-round-watch-xhdpi",
)
class MainActivityTest {{
    @get:Rule
    val compose = createAndroidComposeRule<MainActivity>()

    @Test
    fun showsTheGreeting() {{
        val project = "{self.config.project_name}"
        compose.onNodeWithText(greeting(project)).assertIsDisplayed()
    }}
}}
"""

    def _generate_cpp_tests(self) -> dict[str, Path]:
        """Generate the C++ Catch2 unit-test scaffold (#361).

        Creates ``tests/test_greeting.cpp``, a Catch2 v3 test that links
        only the pure-logic ``greeting`` library — it builds with plain
        CMake + Conan (no Tizen Studio), so later coverage gates (#362)
        can run it on any CI host.

        Returns:
            Dictionary mapping file names to file paths
        """
        files: dict[str, Path] = {}

        tests_dir = self.output_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        files["tests/test_greeting.cpp"] = self._write_file(
            tests_dir / "test_greeting.cpp",
            self._cpp_greeting_test(),
        )

        return files

    def _cpp_greeting_test(self) -> str:
        """Generate the Catch2 test content.

        The generated test exercises real behavior rather than comparing
        two identical string literals: it calls the scaffold's
        ``format_greeting`` function (string assembly in
        ``src/greeting.cpp``) with both the project name and an arbitrary
        name, so the equality assertions verify the assembly logic.

        Returns:
            Content for the Catch2 test source file.
        """
        namespace = cpp_identifier(self.config.package_name)
        return f"""// Catch2 tests for the pure greeting logic (src/greeting.cpp).
// Builds with plain CMake + Conan — no Tizen Studio required.
#include <catch2/catch_test_macros.hpp>
#include <string>

#include "greeting.h"

using {namespace}::format_greeting;

TEST_CASE("greeting is assembled from the project name", "[greeting]") {{
    // format_greeting() assembles its argument into the message, so this
    // verifies real logic rather than comparing two identical literals.
    const std::string project = "{self.config.project_name}";
    REQUIRE(format_greeting(project) == "Hello from " + project + "!");
}}

TEST_CASE("greeting reflects an arbitrary name", "[greeting]") {{
    REQUIRE(format_greeting("tizen") == "Hello from tizen!");
}}
"""
