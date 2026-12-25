"""Flaws that a new C# project's checks must catch."""

from __future__ import annotations

from typing import Final

from tests.languages.flaw import Flaw

# The project's first package, and one with a known hole to put before it.
FIRST_PACKAGE: Final = '    <PackageReference Include="xunit" '
OLD_JSON: Final = (
    '    <PackageReference Include="Newtonsoft.Json" Version="12.0.1" />\n'
)

FLAWS: Final = (
    Flaw(
        name="a format slip",
        check="format.sh",
        evidence=r"src/Planted\.cs\(\d+,\d+\): error WHITESPACE",
        files={
            "src/Planted.cs": (
                "namespace DemoApp\n{\n    internal static class Planted\n    {\n"
                "        public const int Answer   =   42;\n    }\n}\n"
            )
        },
    ),
    Flaw(
        name="a compile error",
        check="lint.sh",
        evidence=r"src/Planted\.cs\(\d+,\d+\): error CS0029",
        files={
            "src/Planted.cs": (
                "namespace DemoApp\n{\n    internal static class Planted\n    {\n"
                '        public const int Count = "three";\n    }\n}\n'
            )
        },
    ),
    Flaw(
        name="an unsafe call",
        check="lint.sh",
        evidence=r"src/Planted\.cs\(\d+,\d+\): error SCS0006",
        files={
            "src/Planted.cs": (
                "using System.Security.Cryptography;\n\n"
                "namespace DemoApp\n{\n    internal static class Planted\n    {\n"
                "        public static byte[] Hash(byte[] secret)\n        {\n"
                "            using var md5 = MD5.Create();\n"
                "            return md5.ComputeHash(secret);\n        }\n    }\n}\n"
            )
        },
    ),
    Flaw(
        name="a failing test",
        check="test.sh",
        evidence=r"Planted\.FailsOnPurpose",
        files={
            "tests/Planted.cs": (
                "using Xunit;\n\nnamespace DemoApp.Tests\n{\n    public class Planted\n"
                "    {\n        [Fact]\n        public void FailsOnPurpose()\n"
                "        {\n            Assert.Equal(1, 1 + 1);\n        }\n    }\n}\n"
            )
        },
    ),
    Flaw(
        name="a dependency with a known hole",
        check="security.sh",
        evidence=r"error NU1903: .*'Newtonsoft\.Json' 12\.0\.1",
        edits={"demo-app.csproj": (FIRST_PACKAGE, OLD_JSON + FIRST_PACKAGE)},
    ),
)
