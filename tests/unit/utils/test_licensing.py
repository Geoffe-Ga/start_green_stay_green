"""Unit tests for the license a generated project ships with."""

import pytest

from start_green_stay_green.utils.licensing import LICENSE_CHOICES
from start_green_stay_green.utils.licensing import NO_LICENSE
from start_green_stay_green.utils.licensing import NO_LICENSE_NOTE
from start_green_stay_green.utils.licensing import ProjectLicense


def test_the_default_is_no_license_and_says_so() -> None:
    """Only the owner can pick, so nothing is claimed for them."""
    assert NO_LICENSE.spdx_id is None
    assert NO_LICENSE.file_text() is None
    assert NO_LICENSE.readme_text == NO_LICENSE_NOTE
    assert "no license yet" in NO_LICENSE_NOTE


def test_mit_names_the_holder_and_the_year() -> None:
    """The text is ready to ship, with no placeholder left."""
    picked = ProjectLicense("mit", "  Ada Lovelace ", 2031)

    text = picked.file_text()

    assert text is not None
    assert text.startswith(
        "MIT License\n\nCopyright (c) 2031 Ada Lovelace\n\nPermission is"
    )
    assert "{" not in text
    assert picked.spdx_id == "MIT"
    assert picked.readme_text == "MIT. See [LICENSE](LICENSE)."


def test_apache_needs_no_holder() -> None:
    """Its text is the same for every project."""
    picked = ProjectLicense("apache-2.0")

    text = picked.file_text()

    assert text is not None
    assert "Version 2.0, January 2004" in text
    assert text.endswith("limitations under the License.\n")
    assert picked.spdx_id == "Apache-2.0"


@pytest.mark.parametrize(("holder", "year"), [("", 2031), ("  ", 2031), ("Ada", 0)])
def test_mit_without_a_holder_or_year_is_refused(holder: str, year: int) -> None:
    """A copyright line with a gap in it never reaches a project."""
    with pytest.raises(ValueError, match="--copyright-holder"):
        ProjectLicense("mit", holder, year)


def test_an_unknown_license_lists_the_choices() -> None:
    """The message is enough to fix the command."""
    with pytest.raises(ValueError, match="Unknown license: gpl") as caught:
        ProjectLicense("gpl")

    assert all(choice in str(caught.value) for choice in LICENSE_CHOICES)
