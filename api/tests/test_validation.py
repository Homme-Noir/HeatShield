"""Tests for the shared input helpers in ``shared/validation.py``, used by every feature."""

import pytest

from heatshield_api.shared.errors import ValidationError
from heatshield_api.shared.validation import (
    int_param,
    optional_text,
    positive_int,
    reject_unknown_fields,
    require_text,
)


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


def test_positive_int_accepts_json_whole_numbers_from_one():
    assert positive_int(1, "centre_id") == 1
    assert positive_int(42, "centre_id") == 42


@pytest.mark.parametrize("value", ["1", 1.5, 1.0, True, False, 0, -1, None, [1]])
def test_positive_int_rejects_text_decimals_booleans_and_non_positive(value):
    with pytest.raises(ValidationError, match=r"^centre_id must be a positive whole number$"):
        positive_int(value, "centre_id")


def test_reject_unknown_fields():
    reject_unknown_fields({"a": 1, "b": 2}, {"a", "b", "c"})
    reject_unknown_fields({}, {"a"})
    with pytest.raises(ValidationError, match=r"^Unknown field: z$"):
        reject_unknown_fields({"a": 1, "z": 2}, {"a"})


def test_positive_int_accepts_largest_id_the_database_can_store():
    assert positive_int(2**63 - 1, "centre_id") == 2**63 - 1


@pytest.mark.parametrize("value", [2**63, 10**30])
def test_positive_int_rejects_ids_too_large_for_the_database(value):
    with pytest.raises(ValidationError, match=r"^centre_id must be a positive whole number$"):
        positive_int(value, "centre_id")
