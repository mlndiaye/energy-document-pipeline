import json
from collections.abc import Callable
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


def _client_returning(content: dict) -> Callable[[str, dict], dict]:
    def client(host: str, payload: dict) -> dict:
        requested = payload["messages"][1]["content"]
        filtered = {field_id: value for field_id, value in content.items() if field_id in requested}
        return {"message": {"content": json.dumps(filtered)}}

    return client


_AGREEING_CONTENT = {
    "production_totale_annuelle": {
        "found": True,
        "raw_value": "0,1",
        "source_excerpt": "Production totale : 0,1 TWh",
    },
    "part_nucleaire_production": {
        "found": True,
        "raw_value": "80,0",
        "source_excerpt": "Nucléaire 0,08 TWh / 80,0 %",
    },
    "part_eolien_production": {
        "found": True,
        "raw_value": "6,0",
        "source_excerpt": "Éolien : 6,0 %",
    },
}


def test_build_report_matches_on_exact_fixture(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)
    csv_path = tmp_path / "fixture.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    report = build_report(
        pdf_path=pdf_path,
        csv_path=csv_path,
        quarantine_path=quarantine_path,
        tolerance_pct=1.0,
        llm_client=_client_returning(_AGREEING_CONTENT),
    )

    by_field = {r.field_id: r for r in report.field_outcomes}

    # 4 rows x 50000 MW x 0.5h / 1e6 = 0.1 TWh total, matching the PDF fixture exactly
    assert by_field["production_totale_annuelle"].csv_value == 0.1
    assert by_field["production_totale_annuelle"].pdf_value == 0.1
    assert by_field["production_totale_annuelle"].status == "OK"

    assert by_field["part_nucleaire_production"].csv_value == 80.0
    assert by_field["part_nucleaire_production"].pdf_value == 80.0
    assert by_field["part_nucleaire_production"].status == "OK"

    agreement_by_field = {a.field_id: a.status for a in report.agreements}
    assert agreement_by_field["production_totale_annuelle"] == "AGREE"
    assert agreement_by_field["part_nucleaire_production"] == "AGREE"

    assert report.review_items == []


def test_build_report_flags_disagreement_for_review(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)
    csv_path = tmp_path / "fixture.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    disagreeing_content = {
        **_AGREEING_CONTENT,
        "production_totale_annuelle": {
            "found": True,
            "raw_value": "0,2",
            "source_excerpt": "Production totale : 0,2 TWh",
        },
    }

    report = build_report(
        pdf_path=pdf_path,
        csv_path=csv_path,
        quarantine_path=quarantine_path,
        tolerance_pct=1.0,
        llm_client=_client_returning(disagreeing_content),
    )

    # the LLM value (0,2) also differs from the CSV recomputation (0,1), so this field is
    # expected to collect *two* review reasons; check membership, not exact equality,
    # to avoid depending on ordering between the two reasons.
    reasons_for_production = {
        item.reason for item in report.review_items if item.field_id == "production_totale_annuelle"
    }
    assert "regex_llm_disagreement" in reasons_for_production


def test_build_report_flags_llm_not_found_without_crashing(tmp_path: Path) -> None:
    pdf_path = tmp_path / "fixture.pdf"
    _build_fixture_pdf(pdf_path)
    csv_path = tmp_path / "fixture.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    not_found_content = {
        field_id: {"found": False, "raw_value": "", "source_excerpt": ""}
        for field_id in _AGREEING_CONTENT
    }

    report = build_report(
        pdf_path=pdf_path,
        csv_path=csv_path,
        quarantine_path=quarantine_path,
        tolerance_pct=1.0,
        llm_client=_client_returning(not_found_content),
    )

    assert len(report.field_outcomes) == 3
    assert all(fo.status == "NON_RESOLU" for fo in report.field_outcomes)
    assert {fo.field_id for fo in report.field_outcomes} == set(_AGREEING_CONTENT.keys())

    reasons = {item.field_id for item in report.review_items if item.reason == "llm_not_found"}
    assert reasons == set(_AGREEING_CONTENT.keys())
