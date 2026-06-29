from __future__ import annotations

import json
from typing import Any


def parse_json_object(value: str) -> dict[str, Any]:
    return json.loads(extract_json_object(value))


def extract_json_object(value: str) -> str:
    text = value.strip()

    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()

    start_index = text.find("{")
    end_index = text.rfind("}")

    if start_index == -1 or end_index == -1 or end_index < start_index:
        return text

    return text[start_index : end_index + 1]
