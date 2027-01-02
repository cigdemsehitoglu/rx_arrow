# SPDX-License-Identifier: Apache-2.0
import pytest

from rx_arrow import normalize_ndc, same_a_rated_te_code
from rx_arrow.exceptions import InvalidNdcError


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1234-5678-90", "01234567890"),
        ("12345-678-90", "12345067890"),
        ("12345-6789-0", "12345678900"),
        ("12345-6789-01", "12345678901"),
        (" 01234567890 ", "01234567890"),
    ],
)
def test_normalization(value: str, expected: str) -> None:
    assert normalize_ndc(value) == expected


@pytest.mark.parametrize(
    "value",
    ["", "1234567890", "123456789012", "abcd-5678-90", "12345--90", "١٢٣٤٥٦٧٨٩٠١", "1-234-5678-90"],
)
def test_reject_ambiguous(value: str) -> None:
    with pytest.raises(InvalidNdcError):
        normalize_ndc(value)


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("AA", "AA", True),
        ("AB", "AB", True),
        ("AB1", "AB1", True),
        ("AB2", "AB2", True),
        ("AB9", "AB9", True),
        ("AN", "AN", True),
        ("AO", "AO", True),
        ("AP", "AP", True),
        ("AT", "AT", True),
        ("AB1", "AB2", False),
        ("AB", "AB1", False),
        ("AA", "AB", False),
        ("", "AB", False),
        (None, "AB", False),
        ("BX", "BX", False),
        ("BN", "AB", False),
        ("AB", "BX", False),
        (" ab1 ", "AB1", True),
    ],
)
def test_exact_a_rated_te_code_comparison(
    left: str | None, right: str | None, expected: bool
) -> None:
    assert same_a_rated_te_code(left, right) is expected


@pytest.mark.parametrize("value", ["A", "AB0", "AB10", "AB-1", "AB1X", "A1", "UNKNOWN"])
def test_reject_malformed_or_unsupported_a_rated_te_codes(value: str) -> None:
    with pytest.raises(ValueError, match="Invalid or unsupported"):
        same_a_rated_te_code(value, value)


def test_te_code_comparison_rejects_non_string_values() -> None:
    with pytest.raises(TypeError, match="string or None"):
        same_a_rated_te_code(123, "AB")  # type: ignore[arg-type]
