from energy_document_pipeline.checks.agreement import compare_extraction_methods
from energy_document_pipeline.ingest.llm_extract import LlmFieldResult
from energy_document_pipeline.ingest.text_fields import ExtractedValue


def test_compare_extraction_methods_agree() -> None:
    regex_results = {
        "production_totale_annuelle": ExtractedValue(
            field_id="production_totale_annuelle",
            raw_value="539,0",
            page_number=7,
            source_excerpt="x",
        ),
        "part_nucleaire_production": ExtractedValue(
            field_id="part_nucleaire_production",
            raw_value="67,1",
            page_number=7,
            source_excerpt="x",
        ),
    }
    llm_results = {
        "production_totale_annuelle": LlmFieldResult(
            field_id="production_totale_annuelle", found=True, raw_value="539,0", source_excerpt="x"
        ),
        "part_nucleaire_production": LlmFieldResult(
            field_id="part_nucleaire_production", found=True, raw_value="67,1", source_excerpt="x"
        ),
    }

    results = compare_extraction_methods(regex_results, llm_results)
    by_field = {r.field_id: r for r in results}

    assert by_field["production_totale_annuelle"].status == "AGREE"
    assert by_field["part_nucleaire_production"].status == "AGREE"


def test_compare_extraction_methods_disagree() -> None:
    regex_results = {
        "production_totale_annuelle": ExtractedValue(
            field_id="production_totale_annuelle",
            raw_value="539,0",
            page_number=7,
            source_excerpt="x",
        ),
    }
    llm_results = {
        "production_totale_annuelle": LlmFieldResult(
            field_id="production_totale_annuelle", found=True, raw_value="540,0", source_excerpt="x"
        ),
    }

    results = compare_extraction_methods(regex_results, llm_results)
    by_field = {r.field_id: r for r in results}

    assert by_field["production_totale_annuelle"].status == "DISAGREE"
    assert by_field["production_totale_annuelle"].regex_value == 539.0
    assert by_field["production_totale_annuelle"].llm_value == 540.0


def test_compare_extraction_methods_llm_not_found() -> None:
    regex_results = {
        "production_totale_annuelle": ExtractedValue(
            field_id="production_totale_annuelle",
            raw_value="539,0",
            page_number=7,
            source_excerpt="x",
        ),
    }
    llm_results = {
        "production_totale_annuelle": LlmFieldResult(
            field_id="production_totale_annuelle", found=False, raw_value="", source_excerpt=""
        ),
    }

    results = compare_extraction_methods(regex_results, llm_results)
    by_field = {r.field_id: r for r in results}

    assert by_field["production_totale_annuelle"].status == "LLM_NOT_FOUND"
    assert by_field["production_totale_annuelle"].llm_value is None


def test_compare_extraction_methods_llm_ambiguous() -> None:
    regex_results = {
        "production_totale_annuelle": ExtractedValue(
            field_id="production_totale_annuelle",
            raw_value="539,0",
            page_number=7,
            source_excerpt="x",
        ),
    }
    llm_results = {
        "production_totale_annuelle": LlmFieldResult(
            field_id="production_totale_annuelle",
            found=False,
            raw_value="",
            source_excerpt="",
            ambiguous=True,
        ),
    }

    results = compare_extraction_methods(regex_results, llm_results)
    by_field = {r.field_id: r for r in results}

    assert by_field["production_totale_annuelle"].status == "LLM_AMBIGUOUS"
    assert by_field["production_totale_annuelle"].llm_value is None
