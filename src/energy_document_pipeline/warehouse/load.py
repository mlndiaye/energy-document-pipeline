from __future__ import annotations

import json

import duckdb

from energy_document_pipeline.checks.compare import ComparisonResult
from energy_document_pipeline.checks.review_queue import ReviewItem
from energy_document_pipeline.collect.download import SourceMeta
from energy_document_pipeline.ingest.llm_extract import LlmFieldResult
from energy_document_pipeline.ingest.text_fields import ExtractedValue


def _upsert_document(conn: duckdb.DuckDBPyConnection, meta: SourceMeta, kind: str) -> None:
    conn.execute(
        """
        INSERT INTO documents (document_id, kind, url, local_path, retrieved_at, license_note)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (document_id) DO NOTHING
        """,
        [meta.sha256, kind, meta.url, meta.local_path, meta.retrieved_at, meta.license_note],
    )


def load_run(
    conn: duckdb.DuckDBPyConnection,
    run_id: str,
    started_at: str,
    tolerance_pct: float,
    llm_model: str,
    llm_host: str,
    pdf_document: SourceMeta,
    csv_document: SourceMeta,
    regex_results: dict[str, ExtractedValue],
    llm_results: dict[str, LlmFieldResult],
    field_outcomes: list[ComparisonResult],
    review_items: list[ReviewItem],
) -> None:
    conn.execute("BEGIN TRANSACTION")

    _upsert_document(conn, pdf_document, kind="pdf")
    _upsert_document(conn, csv_document, kind="csv")

    conn.execute(
        """
        INSERT INTO runs (run_id, started_at, tolerance_pct, llm_model, llm_host,
                           pdf_document_id, csv_document_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            run_id,
            started_at,
            tolerance_pct,
            llm_model,
            llm_host,
            pdf_document.sha256,
            csv_document.sha256,
        ],
    )

    for outcome in field_outcomes:
        conn.execute(
            """
            INSERT INTO mesures (run_id, field_id, pdf_value, csv_value, relative_diff_pct, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                run_id,
                outcome.field_id,
                outcome.pdf_value,
                outcome.csv_value,
                outcome.relative_diff_pct,
                outcome.status,
            ],
        )

    for field_id, regex_result in regex_results.items():
        conn.execute(
            """
            INSERT INTO lignee (run_id, field_id, method, page_number, raw_value, source_excerpt, accepted)
            VALUES (?, ?, 'regex', ?, ?, ?, TRUE)
            """,
            [
                run_id,
                field_id,
                regex_result.page_number,
                regex_result.raw_value,
                regex_result.source_excerpt,
            ],
        )

    for field_id, llm_result in llm_results.items():
        for candidate in llm_result.candidates:
            accepted = (
                llm_result.found
                and candidate.page_number == llm_result.page_number
                and candidate.raw_value == llm_result.raw_value
            )
            conn.execute(
                """
                INSERT INTO lignee (run_id, field_id, method, page_number, raw_value, source_excerpt, accepted)
                VALUES (?, ?, 'llm', ?, ?, ?, ?)
                """,
                [
                    run_id,
                    field_id,
                    candidate.page_number,
                    candidate.raw_value,
                    candidate.source_excerpt,
                    accepted,
                ],
            )

    for item in review_items:
        conn.execute(
            """
            INSERT INTO revue (run_id, field_id, reason, details, flagged_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                run_id,
                item.field_id,
                item.reason,
                json.dumps(item.details, ensure_ascii=False),
                item.flagged_at,
            ],
        )

    conn.execute("COMMIT")
