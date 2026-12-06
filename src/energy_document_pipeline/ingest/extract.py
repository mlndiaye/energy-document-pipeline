from __future__ import annotations

from pathlib import Path

import pdfplumber

from energy_document_pipeline.ingest.pdf_ocr import (
    extract_fields_from_image,
    ocr_page_text,
    render_page_to_image,
)
from energy_document_pipeline.ingest.text_fields import ExtractedValue, match_fields_in_text


def extract_fields_auto(
    pdf_path: Path, ocr_lang: str = "fra", ocr_dpi: int = 300
) -> dict[str, ExtractedValue]:
    results: dict[str, ExtractedValue] = {}

    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = page.extract_text() or ""

            if text.strip():
                page_results = {
                    field_id: ExtractedValue(
                        field_id=field_id,
                        raw_value=raw_value,
                        page_number=page_number,
                        source_excerpt=source_excerpt,
                    )
                    for field_id, (raw_value, source_excerpt) in match_fields_in_text(text).items()
                }
            else:
                image = render_page_to_image(pdf_path, page_number, dpi=ocr_dpi)
                page_results = extract_fields_from_image(
                    image, page_number=page_number, lang=ocr_lang
                )

            for field_id, value in page_results.items():
                if field_id not in results:
                    results[field_id] = value

    return results


def resolve_page_text(
    pdf_path: Path,
    page: pdfplumber.page.Page,
    page_number: int,
    ocr_lang: str = "fra",
    ocr_dpi: int = 300,
) -> str:
    text = page.extract_text() or ""
    if text.strip():
        return text
    return ocr_page_text(pdf_path, page_number, dpi=ocr_dpi, lang=ocr_lang)
