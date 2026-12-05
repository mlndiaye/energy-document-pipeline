from pathlib import Path

import numpy as np
import pdfplumber
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from PIL import Image, ImageFilter

from energy_document_pipeline.ingest.extract import extract_fields_auto
from energy_document_pipeline.ingest.pdf_ocr import render_page_to_image


def _build_digital_fixture_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Nucléaire", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "0,08 TWh / 80,0 %", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "Production totale : 0,1 TWh", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))


def _build_scanned_style_fixture_pdf(path: Path, tmp_path: Path) -> None:
    digital_path = tmp_path / "source_for_scan.pdf"
    _build_digital_fixture_pdf(digital_path)

    clean_image = render_page_to_image(digital_path, page_number=1, dpi=300)
    degraded = clean_image.convert("L").rotate(2, expand=True, fillcolor=255)
    degraded = degraded.filter(ImageFilter.GaussianBlur(radius=1.0))
    arr = np.array(degraded).astype(np.int16)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 10, arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    degraded = Image.fromarray(arr)

    image_path = tmp_path / "degraded.png"
    degraded.save(image_path)

    scan_pdf = FPDF(unit="mm", format="a4")
    scan_pdf.add_page()
    scan_pdf.image(str(image_path), x=0, y=0, w=210, h=297)
    scan_pdf.output(str(path))


def test_router_uses_digital_extraction_when_text_layer_exists(tmp_path: Path, monkeypatch) -> None:
    pdf_path = tmp_path / "digital.pdf"
    _build_digital_fixture_pdf(pdf_path)

    def _fail_if_called(*args, **kwargs):
        raise AssertionError("OCR should not be called for a page with a real text layer")

    monkeypatch.setattr(
        "energy_document_pipeline.ingest.extract.extract_fields_from_image", _fail_if_called
    )

    results = extract_fields_auto(pdf_path)

    assert results["production_totale_annuelle"].raw_value == "0,1"
    assert results["part_nucleaire_production"].raw_value == "80,0"


def test_router_falls_back_to_ocr_when_page_has_no_text_layer(tmp_path: Path) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    _build_scanned_style_fixture_pdf(pdf_path, tmp_path)

    with pdfplumber.open(pdf_path) as pdf:
        assert (pdf.pages[0].extract_text() or "") == ""

    results = extract_fields_auto(pdf_path)

    assert results["production_totale_annuelle"].raw_value == "0,1"
    assert results["part_nucleaire_production"].raw_value == "80,0"
