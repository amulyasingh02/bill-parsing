from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.core.errors import BillValidationError
from app.schemas.bill import BillData
from app.utils.json import parse_json_object


GSTIN_PATTERN = re.compile(
    r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][A-Z0-9]Z[A-Z0-9]$"
)
PAN_PATTERN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
PINCODE_PATTERN = re.compile(r"^[1-9][0-9]{5}$")


def validate_bill_data(
    raw_llm_output: str,
    *,
    filename_hash: str | None = None,
) -> BillData:
    parsed_data = parse_llm_json(raw_llm_output, filename_hash=filename_hash)
    bill_data = validate_bill_schema(parsed_data, filename_hash=filename_hash)
    return attach_validation_warnings(bill_data)


def parse_llm_json(
    raw_llm_output: str,
    *,
    filename_hash: str | None = None,
) -> dict[str, Any]:
    try:
        parsed_data = parse_json_object(raw_llm_output)
    except ValueError as exc:
        raise BillValidationError(
            "LLM output is not valid JSON.",
            code="invalid_json",
            filename_hash=filename_hash,
        ) from exc

    if not isinstance(parsed_data, dict):
        raise BillValidationError(
            "LLM output JSON must be an object.",
            code="json_not_object",
            filename_hash=filename_hash,
        )

    return parsed_data


def validate_bill_schema(
    parsed_data: dict[str, Any],
    *,
    filename_hash: str | None = None,
) -> BillData:
    try:
        return BillData.model_validate(parsed_data)
    except ValidationError as exc:
        raise BillValidationError(
            "Extracted bill data does not match the schema.",
            code="schema_validation_failed",
            filename_hash=filename_hash,
        ) from exc


def attach_validation_warnings(bill_data: BillData) -> BillData:
    warnings = list(bill_data.confidence_notes)

    add_identifier_warning(
        warnings,
        label="vendor_gstin",
        value=bill_data.vendor_gstin,
        validator=is_valid_gstin,
    )
    add_identifier_warning(
        warnings,
        label="customer_gstin",
        value=bill_data.customer_gstin,
        validator=is_valid_gstin,
    )
    add_identifier_warning(
        warnings,
        label="vendor_pan",
        value=bill_data.vendor_pan,
        validator=is_valid_pan,
    )
    add_identifier_warning(
        warnings,
        label="vendor_pincode",
        value=bill_data.vendor_pincode,
        validator=is_valid_pincode,
    )

    if has_value(bill_data.card_last_four_digits) and not is_card_last_four_digits(
        bill_data.card_last_four_digits
    ):
        warnings.append("card_last_four_digits is not a 4 digit value")

    if not has_any_key_field(bill_data):
        warnings.append("no key bill fields were extracted")

    return bill_data.model_copy(update={"confidence_notes": unique_warnings(warnings)})


def add_identifier_warning(
    warnings: list[str],
    *,
    label: str,
    value: str | None,
    validator: Callable[[str | None], bool],
) -> None:
    if has_value(value) and not validator(value):
        warnings.append(f"{label} has an invalid format")


def has_any_key_field(bill_data: BillData) -> bool:
    return any(
        has_value(value)
        for value in (
            bill_data.vendor_name,
            bill_data.vendor_gstin,
            bill_data.invoice_number,
            bill_data.invoice_date,
            bill_data.total_amount,
        )
    )


def is_valid_gstin(value: str | None) -> bool:
    if not has_value(value):
        return False

    return bool(GSTIN_PATTERN.match(value.strip().upper()))


def is_valid_pan(value: str | None) -> bool:
    if not has_value(value):
        return False

    return bool(PAN_PATTERN.match(value.strip().upper()))


def is_valid_pincode(value: str | None) -> bool:
    if not has_value(value):
        return False

    return bool(PINCODE_PATTERN.match(value.strip()))


def is_card_last_four_digits(value: str | None) -> bool:
    if not has_value(value):
        return False

    return bool(re.fullmatch(r"[0-9]{4}", value.strip()))


def has_value(value: object) -> bool:
    if value is None:
        return False

    if isinstance(value, str):
        return bool(value.strip())

    return True


def unique_warnings(warnings: list[str]) -> list[str]:
    seen = set()
    unique = []

    for warning in warnings:
        if warning in seen:
            continue

        seen.add(warning)
        unique.append(warning)

    return unique
