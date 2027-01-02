# SPDX-License-Identifier: Apache-2.0
"""Streaming parser for the FDA NDC Directory product text file.

The FDA product file is UTF-8, tab-delimited text. :class:`NdcProduct` is the
row contract shared with the package-file parser: every source value remains
text, empty values remain ``""``, and multi-value fields remain semicolon-
delimited strings. No RxCUI, activity, or date interpretation is performed.
"""

from __future__ import annotations

import csv
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

from rx_arrow.exceptions import BundleError


class NdcProductFileError(BundleError):
    """The FDA NDC product file has an invalid header or row structure."""


@dataclass(frozen=True, slots=True)
class NdcProduct:
    """One FDA product-file row, with identifiers and dates preserved as text.

    Empty source cells are represented by empty strings. Fields containing
    multiple values (for example ``SubstanceName``) retain FDA's original
    semicolon-separated representation. This model deliberately has no
    ``rxcui`` or ``active`` field because product rows do not establish either.
    """

    product_id: str
    product_ndc: str
    product_type_name: str
    proprietary_name: str
    proprietary_name_suffix: str
    non_proprietary_name: str
    dosage_form_name: str
    route_name: str
    start_marketing_date: str
    end_marketing_date: str
    marketing_category_name: str
    application_number: str
    labeler_name: str
    substance_name: str
    strength_number: str
    strength_unit: str
    pharm_classes: str
    dea_schedule: str
    ndc_exclude_flag: str
    listing_record_certified_through: str


class _NdcProductValues(TypedDict):
    product_id: str
    product_ndc: str
    product_type_name: str
    proprietary_name: str
    proprietary_name_suffix: str
    non_proprietary_name: str
    dosage_form_name: str
    route_name: str
    start_marketing_date: str
    end_marketing_date: str
    marketing_category_name: str
    application_number: str
    labeler_name: str
    substance_name: str
    strength_number: str
    strength_unit: str
    pharm_classes: str
    dea_schedule: str
    ndc_exclude_flag: str
    listing_record_certified_through: str


# FDA's product-file data elements, in the published order. Header matching is
# case-insensitive and ignores underscores because FDA downloads use uppercase
# headers while the definitions page uses mixed-case display names.
_PRODUCT_FIELDS: tuple[tuple[str, str], ...] = (
    ("ProductID", "product_id"),
    ("ProductNDC", "product_ndc"),
    ("ProductTypeName", "product_type_name"),
    ("ProprietaryName", "proprietary_name"),
    ("ProprietaryNameSuffix", "proprietary_name_suffix"),
    ("NonProprietaryName", "non_proprietary_name"),
    ("DosageFormName", "dosage_form_name"),
    ("RouteName", "route_name"),
    ("StartMarketingDate", "start_marketing_date"),
    ("EndMarketingDate", "end_marketing_date"),
    ("MarketingCategoryName", "marketing_category_name"),
    ("ApplicationNumber", "application_number"),
    ("LabelerName", "labeler_name"),
    ("SubstanceName", "substance_name"),
    ("StrengthNumber", "strength_number"),
    ("StrengthUnit", "strength_unit"),
    ("Pharm_Classes", "pharm_classes"),
    ("DEASchedule", "dea_schedule"),
    ("NDC_Exclude_Flag", "ndc_exclude_flag"),
    ("Listing_Record_Certified_Through", "listing_record_certified_through"),
)

# FDA marks these three product-file elements as nullable. Their headers are
# still part of the full file layout and therefore remain required.
_NULLABLE_COLUMNS = frozenset(
    {"ProprietaryNameSuffix", "EndMarketingDate", "ApplicationNumber"}
)
_REQUIRED_COLUMNS = frozenset(
    column for column, _ in _PRODUCT_FIELDS if column not in _NULLABLE_COLUMNS
)


def _normalise_header(value: str) -> str:
    """Return a comparison key without changing the values read from a row."""

    return value.strip().casefold().replace("_", "")


def iter_ndc_products(
    path: str | Path,
    *,
    encoding: str = "utf-8-sig",
) -> Iterator[NdcProduct]:
    """Yield product rows from an FDA ``product.txt`` file one at a time.

    The parser opens the path as UTF-8 text (accepting an optional UTF-8 BOM)
    and reads tab-delimited records incrementally. Unknown named columns are
    ignored for forward compatibility. Missing required headers, duplicate
    headers, or records whose field count differs from the header raise
    :class:`NdcProductFileError` with the source filename and physical row.

    Args:
        path: Path to the FDA product text file.
        encoding: Text encoding. Defaults to UTF-8 with optional BOM support.

    Yields:
        Immutable :class:`NdcProduct` records in source order. Duplicate rows
        are preserved; the iterator does not deduplicate or infer status.
    """

    source = Path(path)
    try:
        with source.open("r", encoding=encoding, newline="") as handle:
            reader = csv.reader(handle, delimiter="\t", strict=True)
            try:
                headers = next(reader)
            except StopIteration as exc:
                raise NdcProductFileError(
                    f"{source}: row 1: product file is empty; expected a header row"
                ) from exc
            except csv.Error as exc:
                raise NdcProductFileError(
                    f"{source}: row {reader.line_num or 1}: malformed header: {exc}"
                ) from exc

            positions: dict[str, int] = {}
            for index, header in enumerate(headers):
                key = _normalise_header(header)
                if not key:
                    raise NdcProductFileError(
                        f"{source}: row 1: header column {index + 1} is empty"
                    )
                if key in positions:
                    raise NdcProductFileError(
                        f"{source}: row 1: duplicate header {header!r}"
                    )
                positions[key] = index

            missing = sorted(
                column
                for column in _REQUIRED_COLUMNS
                if _normalise_header(column) not in positions
            )
            if missing:
                raise NdcProductFileError(
                    f"{source}: row 1: missing required header(s): {', '.join(missing)}"
                )

            selected_positions = tuple(
                (field, positions[_normalise_header(column)])
                for column, field in _PRODUCT_FIELDS
                if _normalise_header(column) in positions
            )

            while True:
                try:
                    values = next(reader)
                except StopIteration:
                    break
                except csv.Error as exc:
                    raise NdcProductFileError(
                        f"{source}: row {reader.line_num}: malformed tab-delimited data: {exc}"
                    ) from exc

                row_number = reader.line_num
                if not values:
                    continue
                if len(values) != len(headers):
                    raise NdcProductFileError(
                        f"{source}: row {row_number}: expected {len(headers)} fields, "
                        f"found {len(values)}"
                    )
                row = {field: values[index] for field, index in selected_positions}
                # Nullable FDA columns may be absent from older format variants;
                # provide their documented empty-text representation.
                for column in _NULLABLE_COLUMNS:
                    field = next(
                        field_name
                        for source_column, field_name in _PRODUCT_FIELDS
                        if source_column == column
                    )
                    row.setdefault(field, "")
                yield NdcProduct(**cast(_NdcProductValues, row))
    except UnicodeError as exc:
        raise NdcProductFileError(
            f"{source}: unable to decode product file as {encoding}: {exc}"
        ) from exc
