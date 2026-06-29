from __future__ import annotations

from dataclasses import dataclass

from app.pipeline.validation import has_value, is_valid_gstin
from app.schemas.bill import BillData


@dataclass(frozen=True)
class ConfidenceFactor:
    name: str
    weight: int
    matched: bool


@dataclass(frozen=True)
class ConfidenceResult:
    score: float
    factors: list[ConfidenceFactor]

    @property
    def matched_weight(self) -> int:
        return sum(factor.weight for factor in self.factors if factor.matched)

    @property
    def total_weight(self) -> int:
        return sum(factor.weight for factor in self.factors)


def score_bill_confidence(bill: BillData) -> float:
    return calculate_bill_confidence(bill).score


def calculate_bill_confidence(bill: BillData) -> ConfidenceResult:
    factors = [
        ConfidenceFactor(
            name="vendor_name",
            weight=20,
            matched=has_value(bill.vendor_name),
        ),
        ConfidenceFactor(
            name="vendor_gstin_present",
            weight=10,
            matched=has_value(bill.vendor_gstin),
        ),
        ConfidenceFactor(
            name="vendor_gstin_valid",
            weight=10,
            matched=is_valid_gstin(bill.vendor_gstin),
        ),
        ConfidenceFactor(
            name="invoice_number",
            weight=15,
            matched=has_value(bill.invoice_number),
        ),
        ConfidenceFactor(
            name="invoice_date",
            weight=15,
            matched=has_value(bill.invoice_date),
        ),
        ConfidenceFactor(
            name="total_amount",
            weight=20,
            matched=has_value(bill.total_amount),
        ),
        ConfidenceFactor(
            name="payment_or_reference",
            weight=10,
            matched=has_value(bill.payment_reference)
            or has_value(bill.transaction_id)
            or has_value(bill.reference_number),
        ),
    ]
    result = ConfidenceResult(score=0.0, factors=factors)

    if result.total_weight == 0:
        return result

    return ConfidenceResult(
        score=round(result.matched_weight / result.total_weight, 2),
        factors=factors,
    )


def confidence_notes_from_result(result: ConfidenceResult) -> list[str]:
    return [
        f"missing confidence factor: {factor.name}"
        for factor in result.factors
        if not factor.matched
    ]
