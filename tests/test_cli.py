from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from energy_document_pipeline.cli import build_report

FIXTURE_CSV = """perimetre;nature;date;heure;nucleaire;fioul;charbon;gaz;eolien;solaire;hydraulique;bioenergies
France;Donnees definitives;2024-01-01;00:00;40000;1000;500;2000;3000;1000;2000;500
France;Donnees definitives;2024-01-01;00:30;40000;1000;500;2000;3000;1000;2000;500
France;Donnees definitives;2024-01-01;01:00;40000;1000;500;2000;3000;1000;2000;500
France;Donnees definitives;2024-01-01;01:30;40000;1000;500;2000;3000;1000;2000;500
"""


def _build_fixture_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Nucléaire", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "0,08 TWh / 80,0 %", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.cell(0, 10, "Production totale : 0,1 TWh", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))


def test_build_report_matches_on_exact_fixture(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)
    csv_path = tmp_path / "fixture.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    results = build_report(
        pdf_path=pdf_path,
        csv_path=csv_path,
        quarantine_path=quarantine_path,
        tolerance_pct=1.0,
    )

    by_field = {r.field_id: r for r in results}

    # 4 rows x 50000 MW x 0.5h / 1e6 = 0.1 TWh total, matching the PDF fixture exactly
    assert by_field["production_totale_annuelle"].csv_value == 0.1
    assert by_field["production_totale_annuelle"].pdf_value == 0.1
    assert by_field["production_totale_annuelle"].status == "OK"

    assert by_field["part_nucleaire_production"].csv_value == 80.0
    assert by_field["part_nucleaire_production"].pdf_value == 80.0
    assert by_field["part_nucleaire_production"].status == "OK"
