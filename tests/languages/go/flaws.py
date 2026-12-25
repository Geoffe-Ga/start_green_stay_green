"""Flaws that a new Go project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# x/text at a version whose language.Parse can be made to crash, with the sums
# that `go mod tidy` writes for it.
OLD_TEXT: Final = "golang.org/x/text v0.3.5"
OLD_TEXT_SUMS: Final = (
    f"{OLD_TEXT} h1:i6eZZ+zk0SOf0xgBpEpPD18qWcJda6q1sxt3S0kzyUQ=\n"
    f"{OLD_TEXT}/go.mod h1:5Zoc/QRtKVWzQhOtBMvqHzDpF6irO9z98xDceosuGiQ=\n"
    "golang.org/x/tools v0.0.0-20180917221912-90fa682c2a6e/go.mod "
    "h1:n7NCudcB/nEzxVGmLbDWY5pfWTLqBcC2KZ6jyYvM4mQ=\n"
)

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"^diff cmd/demo_app/planted\.go",
        files={"cmd/demo_app/planted.go": "package main\n\nconst  answer = 42\n"},
    ),
    Flaw(
        name="an unsafe call",
        check="lint.sh",
        evidence=r"^cmd/demo_app/planted\.go:\d+:\d+: G204: ",
        files={
            "cmd/demo_app/planted.go": (
                'package main\n\nimport (\n\t"os"\n\t"os/exec"\n)\n\n'
                "// Run starts whatever program the environment names.\n"
                "func Run() error {\n"
                '\treturn exec.Command(os.Getenv("PROGRAM")).Run()\n}\n'
            )
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"^--- FAIL: TestFailsOnPurpose",
        files={
            "cmd/demo_app/planted_test.go": (
                'package main\n\nimport "testing"\n\n'
                "func TestFailsOnPurpose(t *testing.T) {\n"
                '\tt.Error("one is not two")\n}\n'
            )
        },
    ),
    Flaw(
        name="a type error",
        check="build.sh",
        evidence=r"planted\.go:3:\d+: cannot use \"three\"",
        files={"cmd/demo_app/planted.go": 'package main\n\nvar count int = "three"\n'},
    ),
    Flaw(
        name="a call to a dependency's known hole",
        check="security.sh",
        evidence=r"^Vulnerability #\d+: GO-2021-0113",
        files={
            "cmd/planted/main.go": (
                "// Command planted reads a language's name.\npackage main\n\n"
                'import (\n\t"fmt"\n\t"os"\n\n\t"golang.org/x/text/language"\n)\n\n'
                "func main() {\n\tfmt.Println(language.Parse(os.Args[1]))\n}\n"
            ),
            "go.sum": OLD_TEXT_SUMS,
        },
        edits={
            "go.mod": ("module demo_app\n", f"module demo_app\n\nrequire {OLD_TEXT}\n")
        },
    ),
)
