from pathlib import Path

from energy_document_pipeline.checks.compare import ComparisonResult, unresolved
from energy_document_pipeline.checks.review_queue import ReviewItem
from energy_document_pipeline.collect.download import SourceMeta
from energy_document_pipeline.ingest.llm_extract import LlmCandidate, LlmFieldResult
from energy_document_pipeline.ingest.text_fields import ExtractedValue
from energy_document_pipeline.warehouse.load import load_run
from energy_document_pipeline.warehouse.schema import connect

PDF_DOC = SourceMeta(
    url="http://example.com/report.pdf",
    local_path="data/raw/report.pdf",
    retrieved_at="2026-12-06T10:00:00+00:00",
    sha256="pdf-sha",
    license_note="note",
)
CSV_DOC = SourceMeta(
    url="http://example.com/data.csv",
    local_path="data/raw/data.csv",
    retrieved_at="2026-12-06T10:00:00+00:00",
    sha256="csv-sha",
    license_note="note",
)


def test_load_run_inserts_documents_and_run(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")

    load_run(
        conn,
        run_id="run1",
        started_at="2026-12-06T10:00:00+00:00",
        tolerance_pct=1.0,
        llm_model="llama3.1:8b",
        llm_host="http://localhost:11434",
        pdf_document=PDF_DOC,
        csv_document=CSV_DOC,
        regex_results={},
        llm_results={},
        field_outcomes=[],
        review_items=[],
    )

    documents = conn.execute(
        "SELECT document_id, kind FROM documents ORDER BY document_id"
    ).fetchall()
    assert documents == [("csv-sha", "csv"), ("pdf-sha", "pdf")]
    runs = conn.execute("SELECT run_id, llm_model FROM runs").fetchall()
    assert runs == [("run1", "llama3.1:8b")]


def test_load_run_does_not_duplicate_documents_across_runs(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")

    for run_id in ("run1", "run2"):
        load_run(
            conn,
            run_id=run_id,
            started_at="2026-12-06T10:00:00+00:00",
            tolerance_pct=1.0,
            llm_model="llama3.1:8b",
            llm_host="http://localhost:11434",
            pdf_document=PDF_DOC,
            csv_document=CSV_DOC,
            regex_results={},
            llm_results={},
            field_outcomes=[],
            review_items=[],
        )

    assert conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 2


def test_load_run_inserts_mesures_lignee_and_revue(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")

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
            found=True,
            raw_value="539,0",
            source_excerpt="x",
            page_number=7,
            candidates=[LlmCandidate(page_number=7, raw_value="539,0", source_excerpt="x")],
        ),
        "part_eolien_production": LlmFieldResult(
            field_id="part_eolien_production",
            found=False,
            raw_value="",
            source_excerpt="",
            ambiguous=True,
            candidates=[
                LlmCandidate(page_number=4, raw_value="99,5", source_excerpt="x"),
                LlmCandidate(page_number=7, raw_value="8,7", source_excerpt="y"),
            ],
        ),
    }
    field_outcomes = [
        ComparisonResult("production_totale_annuelle", 539.0, 537.7, -0.24, "OK"),
        unresolved("part_eolien_production", 8.71),
    ]
    review_items = [
        ReviewItem(
            field_id="part_eolien_production",
            reason="llm_ambiguous_across_pages",
            details={"candidates": "..."},
            flagged_at="2026-12-06T10:00:00+00:00",
        )
    ]

    load_run(
        conn,
        run_id="run1",
        started_at="2026-12-06T10:00:00+00:00",
        tolerance_pct=1.0,
        llm_model="llama3.1:8b",
        llm_host="http://localhost:11434",
        pdf_document=PDF_DOC,
        csv_document=CSV_DOC,
        regex_results=regex_results,
        llm_results=llm_results,
        field_outcomes=field_outcomes,
        review_items=review_items,
    )

    mesures = conn.execute("SELECT field_id, status FROM mesures ORDER BY field_id").fetchall()
    assert mesures == [
        ("part_eolien_production", "NON_RESOLU"),
        ("production_totale_annuelle", "OK"),
    ]

    lignee = conn.execute(
        "SELECT field_id, method, page_number, accepted FROM lignee ORDER BY field_id, page_number, method"
    ).fetchall()
    assert lignee == [
        ("part_eolien_production", "llm", 4, False),
        ("part_eolien_production", "llm", 7, False),
        ("production_totale_annuelle", "llm", 7, True),
        ("production_totale_annuelle", "regex", 7, True),
    ]

    revue = conn.execute("SELECT field_id, reason FROM revue").fetchall()
    assert revue == [("part_eolien_production", "llm_ambiguous_across_pages")]
