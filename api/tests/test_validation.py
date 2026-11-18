"""Shared input helpers that the sprint slices (US04a, US05a) will reuse."""

import pytest

from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.validation import int_param, optional_text, require_text


def test_require_text_trims_and_accepts():
    assert require_text("  Bolton  ", "area", 10) == "Bolton"


@pytest.mark.parametrize("value", [None, "", "   ", 5, ["x"], "a\nb", "a\x00", "x" * 11])
def test_require_text_rejects(value):
    with pytest.raises(ValidationError):
        require_text(value, "area", 10)


def test_multiline_allows_newlines_but_not_control_characters():
    assert require_text("line 1\nline 2", "notes", 50, multiline=True) == "line 1\nline 2"
    with pytest.raises(ValidationError):
        require_text("bell\x07", "notes", 50, multiline=True)


def test_optional_text():
    assert optional_text(None, "f", 5) == ""
    assert optional_text("", "f", 5) == ""
    assert optional_text("ok", "f", 5) == "ok"
    with pytest.raises(ValidationError):
        optional_text("toolong", "f", 5)


def test_int_param():
    assert int_param(None, "limit", default=10, low=1, high=50) == 10
    assert int_param("50", "limit", default=10, low=1, high=50) == 50
    for bad in ("0", "51", "abc", "1.5"):
        with pytest.raises(ValidationError):
            int_param(bad, "limit", default=10, low=1, high=50)
