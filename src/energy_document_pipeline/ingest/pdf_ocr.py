from __future__ import annotations

from pathlib import Path

import pytesseract
from pdf2image import convert_from_path
from PIL import Image

from energy_document_pipeline.ingest.text_fields import ExtractedValue, match_fields_in_text


def render_page_to_image(pdf_path: Path, page_number: int, dpi: int = 300) -> Image.Image:
    pages = convert_from_path(pdf_path, dpi=dpi, first_page=page_number, last_page=page_number)
    return pages[0]


def ocr_page_text(pdf_path: Path, page_number: int, dpi: int = 300, lang: str = "fra") -> str:
    image = render_page_to_image(pdf_path, page_number, dpi=dpi)
    return pytesseract.image_to_string(image, lang=lang)


def extract_fields_from_image(
    image: Image.Image, page_number: int, lang: str = "fra"
) -> dict[str, ExtractedValue]:
    text = pytesseract.image_to_string(image, lang=lang)

    return {
        field_id: ExtractedValue(
            field_id=field_id,
            raw_value=raw_value,
            page_number=page_number,
            source_excerpt=source_excerpt,
        )
        for field_id, (raw_value, source_excerpt) in match_fields_in_text(text).items()
    }
