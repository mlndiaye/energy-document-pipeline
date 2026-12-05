from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from energy_document_pipeline.ingest.pdf_digital import extract_fields


def _build_fixture_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Nucléaire", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "0,08 TWh / 80,0 %", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "Production totale : 0,1 TWh", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))


def test_extract_fields_finds_both_phase1_values(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)

    results = extract_fields(pdf_path)

    assert results["production_totale_annuelle"].raw_value == "0,1"
    assert results["production_totale_annuelle"].page_number == 1
    assert "Production totale" in results["production_totale_annuelle"].source_excerpt

    assert results["part_nucleaire_production"].raw_value == "80,0"
    assert results["part_nucleaire_production"].page_number == 1
    assert "Nucléaire" in results["part_nucleaire_production"].source_excerpt
