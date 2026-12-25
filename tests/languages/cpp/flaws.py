"""Flaws that a new C++ project's checks must catch.

clang-tidy and the tests only read files that ``CMakeLists.txt`` names, so
most of these go into the starter code.
"""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# Where a function fits in the starter's source, and a case in its tests.
END_OF_SOURCE: Final = "}  // namespace demo_app\n"
END_OF_INCLUDES: Final = '#include "greeting.h"\n'

NO_RETURN: Final = "int count_letters() {}\n\n"
USE_AFTER_FREE: Final = """\
int read_freed_memory() {
    int* number = new int(1);
    delete number;
    return *number;
}

"""
FAILING_TEST: Final = '\nTEST_CASE("fails on purpose") { REQUIRE(1 + 1 == 3); }\n'

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"^src/planted\.cpp:\d+:\d+: error: code should be clang-formatted",
        files={"src/planted.cpp": "int   answer() { return 42; }\n"},
    ),
    Flaw(
        name="a compile warning",
        check="lint.sh",
        evidence=r"src/greeting\.cpp:\d+:\d+: error: .*\[clang-diagnostic-return-type",
        edits={"src/greeting.cpp": (END_OF_SOURCE, NO_RETURN + END_OF_SOURCE)},
    ),
    Flaw(
        name="a memory error",
        check="lint.sh",
        evidence=r"src/greeting\.cpp:\d+:\d+: error: .*\[clang-analyzer-cplusplus\.New",
        edits={"src/greeting.cpp": (END_OF_SOURCE, USE_AFTER_FREE + END_OF_SOURCE)},
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"\d+ - fails on purpose \(Failed\)",
        edits={
            "tests/test_greeting.cpp": (END_OF_INCLUDES, END_OF_INCLUDES + FAILING_TEST)
        },
    ),
    Flaw(
        name="an unsafe call",
        check="security.sh",
        evidence=r"^src/planted\.cpp:\d+: +\[[45]\] \(\w+\) strcpy",
        files={
            "src/planted.cpp": (
                "#include <cstring>\n\n"
                "void copy(char* target, const char* typed) {\n"
                "    std::strcpy(target, typed);\n}\n"
            )
        },
    ),
)
