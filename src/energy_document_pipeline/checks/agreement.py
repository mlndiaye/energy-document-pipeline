from __future__ import annotations

from dataclasses import dataclass

from energy_document_pipeline.ingest.llm_extract import LlmFieldResult
from energy_document_pipeline.ingest.text_fields import REGEX_COVERED_FIELD_IDS, ExtractedValue
from energy_document_pipeline.standardize.convert import parse_french_number


@dataclass
class AgreementResult:
    field_id: str
    regex_value: float | None
    llm_value: float | None
    status: str  # "AGREE" | "DISAGREE" | "LLM_NOT_FOUND" | "LLM_AMBIGUOUS"


def compare_extraction_methods(
    regex_results: dict[str, ExtractedValue],
    llm_results: dict[str, LlmFieldResult],
) -> list[AgreementResult]:
    results = []

    for field_id in sorted(REGEX_COVERED_FIELD_IDS):
        regex_result = regex_results.get(field_id)
        if regex_result is None:
            continue
        regex_value = parse_french_number(regex_result.raw_value)

        llm_result = llm_results.get(field_id)
        if llm_result is not None and llm_result.found:
            # found=True garantit raw_value numérique (invariant posé par
            # extract_fields_from_pdf/_resolve_candidates).
            llm_value = parse_french_number(llm_result.raw_value)
            status = "AGREE" if regex_value == llm_value else "DISAGREE"
        elif llm_result is not None and llm_result.ambiguous:
            llm_value = None
            status = "LLM_AMBIGUOUS"
        else:
            llm_value = None
            status = "LLM_NOT_FOUND"

        results.append(AgreementResult(field_id, regex_value, llm_value, status))

    return results
