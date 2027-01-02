# SPDX-License-Identifier: Apache-2.0
"""Conservative identifier normalization and exact FDA TE-code comparisons.

Equal TE codes alone do not establish therapeutic equivalence. Products must
also belong to the same applicable Orange Book product heading and match in
strength, dosage form, and route of administration.
"""

import re

from rx_arrow.exceptions import InvalidNdcError

_A_RATED_TE_CODES = frozenset({"AA", "AB", "AN", "AO", "AP", "AT"})
_AB_SUBCODE = re.compile(r"AB[1-9][0-9]*\Z")


def normalize_ndc(value: str) -> str:
    """Return an 11-digit billing NDC.

    Accept 4-4-2, 5-3-2, 5-4-1, 5-4-2, or unhyphenated NDC-11.
    Bare NDC-10 and Excel-truncated identifiers are ambiguous and rejected.
    GTIN/UPC requires distinct validation and is not treated as an NDC.
    """
    value = value.strip()
    parts = value.split("-")
    if len(parts) == 1:
        if len(value) == 11 and value.isascii() and value.isdigit():
            return value
    elif tuple(map(len, parts)) in {(4, 4, 2), (5, 3, 2), (5, 4, 1), (5, 4, 2)}:
        if all(part.isascii() and part.isdigit() for part in parts):
            return "".join(
                part.zfill(width)
                for part, width in zip(parts, (5, 4, 2), strict=True)
            )
    raise InvalidNdcError(f"Invalid or ambiguous NDC: {value!r}; supply explicit segments")


def same_a_rated_te_code(left: str | None, right: str | None) -> bool:
    """Return whether two values contain the same complete A-rated FDA TE code.

    Surrounding whitespace is ignored and codes are compared case-insensitively.
    Missing values and B-rated codes never match. Malformed or unsupported
    non-B values raise ValueError rather than being guessed or prefix-matched.

    This is only an exact code comparison, not a therapeutic-equivalence decision:
    matching codes are insufficient unless the products also share the applicable
    Orange Book heading, strength, dosage form, and route of administration.
    """
    left_code = _a_rated_te_code(left)
    right_code = _a_rated_te_code(right)
    return left_code is not None and left_code == right_code


def _a_rated_te_code(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError("TE code must be a string or None")

    code = value.strip().upper()
    if not code:
        return None
    if code.startswith("B"):
        return None
    if code in _A_RATED_TE_CODES or _AB_SUBCODE.fullmatch(code):
        return code
    raise ValueError(f"Invalid or unsupported A-rated TE code: {value!r}")
