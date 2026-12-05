from __future__ import annotations

from pathlib import Path

import pdfplumber

from energy_document_pipeline.ingest.text_fields import ExtractedValue, match_fields_in_text


def extract_fields(pdf_path: Path) -> dict[str, ExtractedValue]:
    results: dict[str, ExtractedValue] = {}

    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = page.extract_text() or ""

            for field_id, (raw_value, source_excerpt) in match_fields_in_text(text).items():
                if field_id not in results:
                    results[field_id] = ExtractedValue(
                        field_id=field_id,
                        raw_value=raw_value,
                        page_number=page_number,
                        source_excerpt=source_excerpt,
                    )

    return results
