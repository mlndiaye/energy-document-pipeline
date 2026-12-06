from pathlib import Path

from energy_document_pipeline.warehouse.evaluation import (
    missing_value_rate,
    per_field_precision,
    review_rate,
)
from energy_document_pipeline.warehouse.schema import connect


def _seed_mesures(conn, rows: list[tuple[str, str, str]]) -> None:
    seen_runs = set()
    for run_id, field_id, status in rows:
        if run_id not in seen_runs:
            conn.execute(
                "INSERT INTO runs (run_id, started_at, tolerance_pct, llm_model, llm_host) "
                "VALUES (?, ?, ?, ?, ?)",
                [run_id, "2026-12-06T10:00:00+00:00", 1.0, "llama3.1:8b", "http://localhost:11434"],
            )
            seen_runs.add(run_id)
        conn.execute(
            "INSERT INTO mesures (run_id, field_id, pdf_value, csv_value, relative_diff_pct, status) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [run_id, field_id, 1.0, 1.0, 0.0, status],
        )


def test_per_field_precision_counts_ok_among_resolved(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_mesures(
        conn,
        [
            ("r1", "production_totale_annuelle", "OK"),
            ("r2", "production_totale_annuelle", "DOUTEUX"),
            ("r3", "production_totale_annuelle", "NON_RESOLU"),
        ],
    )

    df = per_field_precision(conn)

    assert df.loc[df.field_id == "production_totale_annuelle", "precision_pct"].iloc[0] == 50.0


def test_missing_value_rate_counts_non_resolu(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_mesures(
        conn,
        [
            ("r1", "part_eolien_production", "OK"),
            ("r2", "part_eolien_production", "NON_RESOLU"),
            ("r3", "part_eolien_production", "NON_RESOLU"),
            ("r4", "part_eolien_production", "NON_RESOLU"),
        ],
    )

    df = missing_value_rate(conn)

    assert df.loc[df.field_id == "part_eolien_production", "missing_rate_pct"].iloc[0] == 75.0


def test_review_rate_counts_mesures_with_a_matching_review_row(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_mesures(conn, [("r1", "a", "OK"), ("r1", "b", "NON_RESOLU")])
    conn.execute(
        "INSERT INTO revue (run_id, field_id, reason, details, flagged_at) VALUES (?, ?, ?, ?, ?)",
        ["r1", "b", "llm_not_found", "{}", "2026-12-06T10:00:00+00:00"],
    )

    assert review_rate(conn) == 50.0
