from __future__ import annotations

import re
from dataclasses import dataclass

PRODUCTION_TOTALE_PATTERN = re.compile(r"Production totale\s*:\s*([\d,]+)\s*TWh")
PART_NUCLEAIRE_PATTERN = re.compile(r"Nucléaire\s*\n([\d,]+)\s*TWh\s*/\s*([\d,]+)\s*%")

REGEX_COVERED_FIELD_IDS = frozenset({"production_totale_annuelle", "part_nucleaire_production"})


@dataclass
class ExtractedValue:
    field_id: str
    raw_value: str
    page_number: int
    source_excerpt: str


def match_fields_in_text(text: str) -> dict[str, tuple[str, str]]:
    found: dict[str, tuple[str, str]] = {}

    match = PRODUCTION_TOTALE_PATTERN.search(text)
    if match:
        found["production_totale_annuelle"] = (match.group(1), match.group(0))

    match = PART_NUCLEAIRE_PATTERN.search(text)
    if match:
        found["part_nucleaire_production"] = (match.group(2), match.group(0))

    return found
