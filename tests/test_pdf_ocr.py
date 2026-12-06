from pathlib import Path

import numpy as np
import pandas as pd
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from PIL import Image, ImageFilter

from energy_document_pipeline.checks.compare import compare
from energy_document_pipeline.ingest.pdf_ocr import (
    extract_fields_from_image,
    ocr_page_text,
    render_page_to_image,
)
from energy_document_pipeline.standardize.compute import compute_csv_value
from energy_document_pipeline.standardize.convert import parse_french_number
from energy_document_pipeline.standardize.fields import CsvFieldSpec, FieldDefinition, PdfFieldSpec

SUM_COLUMNS = [
    "fioul",
    "charbon",
    "gaz",
    "nucleaire",
    "eolien",
    "solaire",
    "hydraulique",
    "bioenergies",
]


def _build_fixture_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Nucléaire", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "0,08 TWh / 80,0 %", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "Production totale : 0,1 TWh", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))


def _degrade(image: Image.Image) -> Image.Image:
    degraded = image.convert("L").rotate(2, expand=True, fillcolor=255)
    degraded = degraded.filter(ImageFilter.GaussianBlur(radius=1.0))
    arr = np.array(degraded).astype(np.int16)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 10, arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def test_extract_fields_from_image_reads_degraded_scan(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)

    clean_image = render_page_to_image(pdf_path, page_number=1, dpi=300)
    degraded_image = _degrade(clean_image)

    results = extract_fields_from_image(degraded_image, page_number=1)

    assert results["production_totale_annuelle"].raw_value == "0,1"
    assert results["production_totale_annuelle"].page_number == 1
    assert results["part_nucleaire_production"].raw_value == "80,0"


def test_ocr_extracted_values_pass_the_same_quality_check(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)
    clean_image = render_page_to_image(pdf_path, page_number=1, dpi=300)
    degraded_image = _degrade(clean_image)
    extracted = extract_fields_from_image(degraded_image, page_number=1)

    df = pd.DataFrame(
        {
            "nucleaire": [40000.0] * 4,
            "fioul": [1000.0] * 4,
            "charbon": [500.0] * 4,
            "gaz": [2000.0] * 4,
            "eolien": [3000.0] * 4,
            "solaire": [1000.0] * 4,
            "hydraulique": [2000.0] * 4,
            "bioenergies": [500.0] * 4,
        }
    )

    production_field = FieldDefinition(
        field_id="production_totale_annuelle",
        unit_pivot="TWh",
        csv=CsvFieldSpec(unit="MW", timestep_hours=0.5, sum_columns=SUM_COLUMNS),
        pdf=PdfFieldSpec(aliases=["production totale"], unit="TWh"),
    )
    nuclear_field = FieldDefinition(
        field_id="part_nucleaire_production",
        unit_pivot="%",
        csv=CsvFieldSpec(
            unit="MW",
            timestep_hours=0.5,
            numerator_column="nucleaire",
            denominator_columns=SUM_COLUMNS,
        ),
        pdf=PdfFieldSpec(aliases=["nucléaire"], unit="%"),
    )

    production_result = compare(
        "production_totale_annuelle",
        pdf_value=parse_french_number(extracted["production_totale_annuelle"].raw_value),
        csv_value=compute_csv_value(production_field, df),
        tolerance_pct=1.0,
    )
    nuclear_result = compare(
        "part_nucleaire_production",
        pdf_value=parse_french_number(extracted["part_nucleaire_production"].raw_value),
        csv_value=compute_csv_value(nuclear_field, df),
        tolerance_pct=1.0,
    )

    assert production_result.status == "OK"
    assert nuclear_result.status == "OK"


def test_ocr_page_text_reads_rendered_page(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)

    text = ocr_page_text(pdf_path, page_number=1)

    assert "Production totale : 0,1 TWh" in text
    assert "80,0" in text
