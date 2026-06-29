from __future__ import annotations

from app.core.config import settings


BILL_EXTRACTION_PROMPT_TEMPLATE = """
You are an expert government expense-document extraction system.

Your task is to extract structured information from OCR text obtained from
invoices, receipts, travel tickets, fuel bills, accommodation bills, transport
bills, toll receipts, and miscellaneous expense documents.

The OCR text may contain advertisements, disclaimers, duplicate text, OCR
errors, loyalty information, cashier names, internal references, and payment
terminal details. Ignore irrelevant information.

Rules:
1. Extract only information explicitly present in the document.
2. Do not infer, guess, calculate, or hallucinate values.
3. If a field is unavailable, return null.
4. Return only valid JSON. Do not include markdown or explanations.
5. Preserve date formats from the document.
6. Preserve currency symbols when available.
7. Prefer GSTIN over VAT numbers for Indian documents.
8. Distinguish vendor details from customer details.
9. Extract transaction IDs, UTR numbers, PNR numbers, authorization codes,
   invoice numbers, and payment references separately.
10. Extract hotel stay details only for accommodation bills.
11. Extract travel information only for transport-related documents.
12. Extract fuel information only for fuel receipts.
13. Ignore item-level details unless they materially affect reimbursement.
14. If multiple totals are present, use the final payable amount.
15. Do not extract values from terms and conditions sections.

Return this JSON schema exactly:

{
  "document_type": null,
  "expense_category": null,
  "vendor_name": null,
  "vendor_gstin": null,
  "vendor_pan": null,
  "invoice_number": null,
  "transaction_id": null,
  "reference_number": null,
  "invoice_date": null,
  "invoice_time": null,
  "vendor_address": null,
  "vendor_city": null,
  "vendor_state": null,
  "vendor_pincode": null,
  "place_of_supply": null,
  "customer_name": null,
  "customer_id": null,
  "customer_gstin": null,
  "payment_method": null,
  "payment_reference": null,
  "card_last_four_digits": null,
  "currency": null,
  "subtotal_amount": null,
  "discount_amount": null,
  "taxable_amount": null,
  "cgst_amount": null,
  "sgst_amount": null,
  "igst_amount": null,
  "cess_amount": null,
  "total_tax_amount": null,
  "total_amount": null,
  "travel_details": {
    "origin": null,
    "destination": null,
    "travel_date": null,
    "vehicle_number": null,
    "ticket_number": null,
    "pnr_number": null
  },
  "accommodation_details": {
    "hotel_name": null,
    "check_in_date": null,
    "check_out_date": null,
    "room_number": null,
    "number_of_nights": null
  },
  "fuel_details": {
    "fuel_type": null,
    "quantity": null,
    "rate_per_unit": null,
    "odometer_reading": null
  },
  "confidence_notes": [],
  "raw_ocr_summary": null
}

OCR text:

{{OCR_TEXT}}
""".strip()


def build_bill_extraction_prompt(ocr_text: str) -> str:
    normalized_text = normalize_ocr_text_for_prompt(ocr_text)
    prompt_text = normalized_text[: settings.llm_prompt_max_ocr_chars]
    return BILL_EXTRACTION_PROMPT_TEMPLATE.replace("{{OCR_TEXT}}", prompt_text)


def normalize_ocr_text_for_prompt(ocr_text: str) -> str:
    return "\n".join(line.strip() for line in ocr_text.splitlines() if line.strip())
