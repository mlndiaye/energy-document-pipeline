import json

from energy_document_pipeline.ingest.llm_extract import LlmFieldResult, extract_fields_with_llm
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
            unit="MW", timestep_hours=0.5, numerator_column="nucleaire", denominator_columns=["nucleaire"]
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
    assert received["payload"]["format"]["properties"]["production_totale_annuelle"]["required"] == [
        "found",
        "raw_value",
        "source_excerpt",
    ]
