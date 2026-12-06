import json
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from energy_document_pipeline.ingest.llm_extract import (
    LlmFieldResult,
    extract_fields_from_pdf,
    extract_fields_with_llm,
)
from energy_document_pipeline.standardize.fields import CsvFieldSpec, FieldDefinition, PdfFieldSpec

FIELDS = {
    "production_totale_annuelle": FieldDefinition(
        field_id="production_totale_annuelle",
        unit_pivot="TWh",
        csv=CsvFieldSpec(unit="MW", timestep_hours=0.5, sum_columns=["nucleaire"]),
        pdf=PdfFieldSpec(aliases=["production totale"], unit="TWh"),
    ),
    "part_nucleaire_production": FieldDefinition(
        field_id="part_nucleaire_production",
        unit_pivot="%",
        csv=CsvFieldSpec(
            unit="MW",
            timestep_hours=0.5,
            numerator_column="nucleaire",
            denominator_columns=["nucleaire"],
        ),
        pdf=PdfFieldSpec(aliases=["nucléaire"], unit="%"),
    ),
}


def _fake_client(host: str, payload: dict) -> dict:
    content = {
        "production_totale_annuelle": {
            "found": True,
            "raw_value": "539,0",
            "source_excerpt": "Production totale : 539,0 TWh",
        },
        "part_nucleaire_production": {"found": False, "raw_value": "", "source_excerpt": ""},
    }
    return {"message": {"content": json.dumps(content)}}


def test_extract_fields_with_llm_parses_structured_response() -> None:
    results = extract_fields_with_llm(
        text="Production totale : 539,0 TWh",
        fields=FIELDS,
        model="llama3.1:8b",
        host="http://localhost:11434",
        client=_fake_client,
    )

    assert results["production_totale_annuelle"] == LlmFieldResult(
        field_id="production_totale_annuelle",
        found=True,
        raw_value="539,0",
        source_excerpt="Production totale : 539,0 TWh",
    )
    assert results["part_nucleaire_production"].found is False


def test_extract_fields_with_llm_rejects_hallucinated_value_not_in_excerpt() -> None:
    def hallucinating_client(host: str, payload: dict) -> dict:
        content = {
            "production_totale_annuelle": {
                "found": True,
                "raw_value": "95",
                "source_excerpt": "Production totale : 539,0 TWh",
            }
        }
        return {"message": {"content": json.dumps(content)}}

    results = extract_fields_with_llm(
        text="Production totale : 539,0 TWh",
        fields={"production_totale_annuelle": FIELDS["production_totale_annuelle"]},
        model="llama3.1:8b",
        host="http://localhost:11434",
        client=hallucinating_client,
    )

    assert results["production_totale_annuelle"].found is False


def test_extract_fields_with_llm_sends_host_and_built_payload_to_client() -> None:
    received = {}

    def recording_client(host: str, payload: dict) -> dict:
        received["host"] = host
        received["payload"] = payload
        content = {
            "production_totale_annuelle": {
                "found": True,
                "raw_value": "539,0",
                "source_excerpt": "Production totale : 539,0 TWh",
            }
        }
        return {"message": {"content": json.dumps(content)}}

    extract_fields_with_llm(
        text="Production totale : 539,0 TWh",
        fields={"production_totale_annuelle": FIELDS["production_totale_annuelle"]},
        model="llama3.1:8b",
        host="http://example-ollama:11434",
        client=recording_client,
    )

    assert received["host"] == "http://example-ollama:11434"
    assert received["payload"]["model"] == "llama3.1:8b"
    assert "production totale" in received["payload"]["messages"][1]["content"]
    assert received["payload"]["format"]["properties"]["production_totale_annuelle"][
        "required"
    ] == [
        "found",
        "raw_value",
        "source_excerpt",
    ]


SINGLE_FIELD = {
    "production_totale_annuelle": FIELDS["production_totale_annuelle"],
}


def _build_multi_page_pdf(path: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(0, 10, "Sommaire", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.add_page()
    pdf.cell(0, 10, "Production totale : 0,1 TWh", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.add_page()
    pdf.cell(0, 10, "Page sans rapport", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(str(path))


def test_extract_fields_from_pdf_stops_calling_llm_once_all_fields_found(tmp_path: Path) -> None:
    pdf_path = tmp_path / "multi_page.pdf"
    _build_multi_page_pdf(pdf_path)
    call_count = {"n": 0}

    def client(host: str, payload: dict) -> dict:
        call_count["n"] += 1
        if call_count["n"] > 2:
            raise AssertionError("LLM should not be called a 3rd time once the field is found")
        found = "Production totale" in payload["messages"][1]["content"]
        content = {
            "production_totale_annuelle": {
                "found": found,
                "raw_value": "0,1" if found else "",
                "source_excerpt": "Production totale : 0,1 TWh" if found else "",
            }
        }
        return {"message": {"content": json.dumps(content)}}

    results = extract_fields_from_pdf(
        pdf_path, SINGLE_FIELD, model="llama3.1:8b", host="http://localhost:11434", client=client
    )

    assert results["production_totale_annuelle"].found is True
    assert results["production_totale_annuelle"].raw_value == "0,1"
    assert call_count["n"] == 2
