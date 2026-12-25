"""Flaws that a new Ruby project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

MAGIC: Final = "# frozen_string_literal: true\n\n"

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"^lib/planted\.rb:\d+:\d+: C: .*Layout/",
        files={"lib/planted.rb": f"{MAGIC}ANSWER  =  42\n"},
    ),
    Flaw(
        name="a variable that nothing uses",
        check="lint.sh",
        evidence=r"^lib/planted\.rb:\d+:\d+: W: .*Lint/UselessAssignment",
        files={
            "lib/planted.rb": (
                f"{MAGIC}# Planted.\nmodule Planted\n  def self.count\n"
                "    unused = 1\n    2\n  end\nend\n"
            )
        },
    ),
    Flaw(
        name="an unsafe call",
        check="lint.sh",
        evidence=r"^lib/planted\.rb:\d+:\d+: W: Security/Eval",
        files={
            "lib/planted.rb": (
                f"{MAGIC}# Planted.\nmodule Planted\n  def self.run(typed)\n"
                "    eval(typed)\n  end\nend\n"
            )
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"^rspec \./spec/planted_spec\.rb",
        files={
            "spec/planted_spec.rb": (
                f'{MAGIC}require "spec_helper"\n\nRSpec.describe "planted" do\n'
                '  it "fails on purpose" do\n    expect(1).to eq(2)\n  end\nend\n'
            )
        },
    ),
    # A gem with a known hole would have to be installed first, or Bundler stops
    # before the scan. The same scan reads where the gems come from.
    Flaw(
        name="gems that anyone on the way can swap",
        check="security.sh",
        evidence=r"^Insecure Source URI found: http://rubygems\.org/",
        edits={
            "Gemfile": (
                'source "https://rubygems.org"',
                'source "http://rubygems.org"',
            ),
            "Gemfile.lock": (
                "  remote: https://rubygems.org/",
                "  remote: http://rubygems.org/",
            ),
        },
    ),
)
