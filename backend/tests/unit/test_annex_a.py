"""Lista kontroli ISO/IEC 27001:2022 Annex A."""
import pytest

from app.risks import annex_a


def test_there_are_93_controls_in_four_themes():
    assert len(annex_a.CONTROLS) == 93
    counts = {theme: sum(c.theme == theme for c in annex_a.CONTROLS) for theme in annex_a.THEMES.values()}
    assert counts == {"Organizational": 37, "People": 8, "Physical": 14, "Technological": 34}
    assert len({c.code for c in annex_a.CONTROLS}) == 93


@pytest.mark.parametrize("code, title", [
    ("A.5.1", "Policies for information security"),
    ("A.5.37", "Documented operating procedures"),
    ("A.6.8", "Information security event reporting"),
    ("A.7.14", "Secure disposal or re-use of equipment"),
    ("A.8.13", "Information backup"),
    ("A.8.34", "Protection of information systems during audit testing"),
])
def test_known_controls(code, title):
    assert annex_a.get(code).title == title


@pytest.mark.parametrize("code, valid", [
    ("A.8.13", True), ("a.8.13 ", True), ("8.13", True),
    ("A.8.35", False), ("A.5.0", False), ("A.9.1", False), ("A.12.3.1", False), ("", False),
])
def test_validation(code, valid):
    assert annex_a.is_valid(code) is valid
