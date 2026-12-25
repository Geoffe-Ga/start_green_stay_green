"""The license a generated project ships with, or a plain note that it has none.

One object answers for the LICENSE file, the README section and the
package manifest, so a project never claims a license it has no file for
(Geoffe-Ga/app-goblin#72).
"""

from __future__ import annotations

from dataclasses import dataclass

from start_green_stay_green.utils.assets import ASSET_ROOT

#: npm's word for "no license", which the stored npm manifests carry.
MANIFEST_LICENSE = "UNLICENSED"

LICENSES_DIR = ASSET_ROOT / "reference" / "licenses"

#: The ``--license`` value for "not decided yet", which is the default:
#: only the project's owner can choose how others may use it.
NO_LICENSE_CHOICE = "none"

#: ``--license`` value → SPDX identifier.
SPDX_IDS: dict[str, str] = {
    "mit": "MIT",
    "apache-2.0": "Apache-2.0",
}

LICENSE_CHOICES: tuple[str, ...] = (NO_LICENSE_CHOICE, *SPDX_IDS)

NO_LICENSE_NOTE = """\
This project has no license yet, so nobody else has permission to use, copy
or change it. To allow that, pick a license at https://choosealicense.com and
add it as a `LICENSE` file."""


@dataclass(frozen=True)
class ProjectLicense:
    """A project's license, or the lack of one.

    Attributes:
        choice: One of :data:`LICENSE_CHOICES`.
        holder: Who holds the copyright. Needed for a license whose text
            names them, which is MIT.
        year: The copyright year, for the same licenses.
    """

    choice: str = NO_LICENSE_CHOICE
    holder: str = ""
    year: int = 0

    def __post_init__(self) -> None:
        """Validate the choice.

        Raises:
            ValueError: If the choice is unknown, or its text names a
                copyright holder and none was given.
        """
        if self.choice not in LICENSE_CHOICES:
            msg = (
                f"Unknown license: {self.choice}. "
                f"Choices: {', '.join(LICENSE_CHOICES)}"
            )
            raise ValueError(msg)
        if self.choice == "mit" and not (self.holder.strip() and self.year):
            msg = "The MIT license names a copyright holder: add --copyright-holder"
            raise ValueError(msg)

    @property
    def spdx_id(self) -> str | None:
        """The SPDX identifier for a manifest, or ``None`` without a license."""
        return SPDX_IDS.get(self.choice)

    @property
    def cargo_line(self) -> str:
        """Cargo.toml's ``license`` line.

        Without a license, the crate is marked as one that isn't published.
        crates.io would refuse it, and cargo-deny skips it when it checks
        licenses.
        """
        if self.spdx_id is None:
            return "publish = false"
        return f'license = "{self.spdx_id}"'

    @property
    def npm_name(self) -> str:
        """The ``license`` value in package.json, npm's own word for none."""
        return self.spdx_id or MANIFEST_LICENSE

    @property
    def readme_text(self) -> str:
        """The body of the README's License section."""
        if self.spdx_id is None:
            return NO_LICENSE_NOTE
        return f"{self.spdx_id}. See [LICENSE](LICENSE)."

    def file_text(self) -> str | None:
        """Return the LICENSE file's text, or ``None`` without a license."""
        if self.spdx_id is None:
            return None
        text = (LICENSES_DIR / f"{self.choice}.txt").read_text(encoding="utf-8")
        return text.replace("{year}", str(self.year)).replace(
            "{holder}", self.holder.strip()
        )


NO_LICENSE = ProjectLicense()
