from __future__ import annotations

import json
from typing import Any

from app.core.config import settings
from app.schemas.bill import BillData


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

Return JSON matching this schema exactly:

{{BILL_JSON_SCHEMA}}

Plain OCR text:

{{OCR_TEXT}}

Positioned OCR text:

{{LAYOUT_TEXT}}
""".strip()


def build_bill_json_schema_prompt() -> str:
    return json.dumps(BillData().model_dump(mode="json"), indent=2)


def build_bill_extraction_prompt(ocr_input: Any) -> str:
    ocr_text = getattr(ocr_input, "text", ocr_input)
    layout_text = getattr(ocr_input, "layout_text", "")

    normalized_text = normalize_ocr_text_for_prompt(str(ocr_text))
    normalized_layout_text = normalize_ocr_text_for_prompt(str(layout_text))
    prompt_text = normalized_text[: settings.llm_prompt_max_ocr_chars]
    prompt_layout_text = normalized_layout_text[: settings.llm_prompt_max_ocr_chars]
    return (
        BILL_EXTRACTION_PROMPT_TEMPLATE.replace(
            "{{BILL_JSON_SCHEMA}}", build_bill_json_schema_prompt()
        )
        .replace("{{OCR_TEXT}}", prompt_text)
        .replace(
            "{{LAYOUT_TEXT}}",
            (prompt_layout_text if settings.prompt_containn_layout_text else ""),
        )
    )


def normalize_ocr_text_for_prompt(ocr_text: str) -> str:
    return "\n".join(line.strip() for line in ocr_text.splitlines() if line.strip())
