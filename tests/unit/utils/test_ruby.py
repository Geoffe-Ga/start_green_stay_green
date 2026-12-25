"""Tests for the Ruby naming helper and Gemfile source (#373).

The :func:`ruby_module_name` helper is the single source of truth for
the CamelCase module name shared by the structure and tests
generators, so the scaffolded ``module`` declaration and the constant
the RSpec scaffold describes can never drift apart. The
:func:`ruby_gemfile` helper is likewise the one home of the generated
Gemfile, shared by the structure and dependencies generators.
"""

from __future__ import annotations

import re

import pytest

from start_green_stay_green.utils import ruby


class TestRubyModuleName:
    """Tests for ruby_module_name sanitization rules."""

    @pytest.mark.parametrize(
        ("package_name", "expected"),
        [
            ("wrist_ledger", "WristLedger"),
            ("test_project", "TestProject"),
            ("myapp", "Myapp"),
            ("my-app", "MyApp"),
            ("My_App", "MyApp"),
        ],
    )
    def test_camel_case_module_name(self, package_name: str, expected: str) -> None:
        """Snake/kebab-case package names become CamelCase module names."""
        assert ruby.ruby_module_name(package_name) == expected

    def test_leading_digit_gets_app_prefix(self) -> None:
        """A Ruby constant cannot start with a digit."""
        result = ruby.ruby_module_name("2048_game")
        assert not result[0].isdigit()
        assert result == "App2048Game"

    def test_empty_input_falls_back_to_app(self) -> None:
        """A name with no usable characters falls back to ``App``."""
        assert ruby.ruby_module_name("---") == "App"

    def test_invalid_characters_are_dropped(self) -> None:
        """Characters invalid in a Ruby constant are treated as separators."""
        assert ruby.ruby_module_name("my.app!name") == "MyAppName"


class TestRubyGemfile:
    """Tests for the canonical Gemfile content."""

    def test_gemfile_sources_rubygems(self) -> None:
        """The Gemfile pulls from rubygems.org with frozen literals."""
        content = ruby.ruby_gemfile()
        assert content.startswith("# frozen_string_literal: true")
        assert 'source "https://rubygems.org"' in content

    @pytest.mark.parametrize(
        "gem_name", ["rake", "rspec", "simplecov", "rubocop", "bundler-audit"]
    )
    def test_gemfile_pins_quality_toolchain(self, gem_name: str) -> None:
        """Every quality gem is pinned exactly, so every machine matches."""
        content = ruby.ruby_gemfile()
        assert re.search(rf'gem "{gem_name}", "\d+\.\d+\.\d+"', content)

    def test_gemfile_excludes_rails_only_brakeman(self) -> None:
        """Brakeman is Rails-specific and must not break the scaffold.

        ``brakeman`` exits with an error when pointed at a non-Rails
        project, so wiring it into a plain-Ruby scaffold would emit a
        tool that can never pass; the Gemfile documents it as the
        add-on for when Rails is adopted instead.
        """
        content = ruby.ruby_gemfile()
        assert 'gem "brakeman"' not in content
        assert "Brakeman" in content

    def test_quality_gems_are_development_group_only(self) -> None:
        """Quality tooling lives in the development/test group."""
        content = ruby.ruby_gemfile()
        group_index = content.index("group :development, :test do")
        for gem_name in ("rspec", "rubocop", "simplecov", "bundler-audit"):
            assert content.index(f'gem "{gem_name}"') > group_index
