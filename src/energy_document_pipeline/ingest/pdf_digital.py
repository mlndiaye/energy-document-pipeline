from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

_PRODUCTION_TOTALE_PATTERN = re.compile(r"Production totale\s*:\s*([\d,]+)\s*TWh")
_PART_NUCLEAIRE_PATTERN = re.compile(r"Nucléaire\s*\n([\d,]+)\s*TWh\s*/\s*([\d,]+)\s*%")


@dataclass
class ExtractedValue:
    field_id: str
    raw_value: str
    page_number: int
    source_excerpt: str


def extract_fields(pdf_path: Path) -> dict[str, ExtractedValue]:
    results: dict[str, ExtractedValue] = {}

    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = page.extract_text() or ""

            if "production_totale_annuelle" not in results:
                match = _PRODUCTION_TOTALE_PATTERN.search(text)
                if match:
                    results["production_totale_annuelle"] = ExtractedValue(
                        field_id="production_totale_annuelle",
                        raw_value=match.group(1),
                        page_number=page_number,
                        source_excerpt=match.group(0),
                    )

            if "part_nucleaire_production" not in results:
                match = _PART_NUCLEAIRE_PATTERN.search(text)
                if match:
                    results["part_nucleaire_production"] = ExtractedValue(
                        field_id="part_nucleaire_production",
                        raw_value=match.group(2),
                        page_number=page_number,
                        source_excerpt=match.group(0),
                    )

    return results
