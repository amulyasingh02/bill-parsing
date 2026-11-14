from __future__ import annotations

import json

from app.pipeline.validation import inject_missing_pnr, validate_bill_data


def test_validate_bill_data_nulls_invalid_railway_identifiers() -> None:
    bill = validate_bill_data(
        json.dumps(
            {
                "vendor_name": "IRCTC",
                "vendor_gstin": "PS25244446426311",
                "vendor_pincode": "11",
                "card_last_four_digits": "14646",
                "total_amount": "1120.00",
                "travel_details": {
                    "pnr_number": "12345",
                },
                "confidence_notes": [
                    "IR recovers only 57% of cost of travel on an average."
                ],
            }
        )
    )

    assert bill.vendor_gstin is None
    assert bill.vendor_pincode is None
    assert bill.card_last_four_digits is None
    assert bill.travel_details.pnr_number is None
    assert "vendor_gstin has an invalid format" in bill.confidence_notes
    assert "vendor_pincode has an invalid format" in bill.confidence_notes
    assert "card_last_four_digits is not a 4 digit value" in bill.confidence_notes
    assert "travel_details.pnr_number is not a 10 digit value" in bill.confidence_notes
    assert not any("recovers only" in note for note in bill.confidence_notes)


def test_inject_missing_pnr_adds_pnr_from_ocr_text() -> None:
    raw_output = json.dumps(
        {
            "vendor_name": "IRCTC",
            "travel_details": {
                "origin": "DELHI",
                "pnr_number": None,
            },
        }
    )

    updated_output = inject_missing_pnr(
        raw_output,
        "Journey details\nPNR No. 1234567890\nTrain 22471",
    )
    parsed_output = json.loads(updated_output)

    assert parsed_output["travel_details"]["pnr_number"] == "1234567890"
