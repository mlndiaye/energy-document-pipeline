from pathlib import Path

from energy_document_pipeline.warehouse.queries import (
    get_lignee,
    get_mesures,
    get_revue,
    list_runs,
    mesures_over_time,
)
from energy_document_pipeline.warehouse.schema import connect


def _seed_run(conn, run_id: str, started_at: str, llm_model: str = "llama3.1:8b") -> None:
    conn.execute(
        "INSERT INTO runs (run_id, started_at, tolerance_pct, llm_model, llm_host) "
        "VALUES (?, ?, ?, ?, ?)",
        [run_id, started_at, 1.0, llm_model, "http://localhost:11434"],
    )


def test_list_runs_orders_most_recent_first(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_run(conn, "run1", "2026-12-06T10:00:00")
    _seed_run(conn, "run2", "2026-12-06T11:00:00")

    runs = list_runs(conn)

    assert [r.run_id for r in runs] == ["run2", "run1"]
    assert runs[0].llm_model == "llama3.1:8b"


def test_get_mesures_returns_rows_for_the_given_run(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_run(conn, "run1", "2026-12-06T10:00:00")
    conn.execute(
        "INSERT INTO mesures (run_id, field_id, pdf_value, csv_value, relative_diff_pct, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ["run1", "production_totale_annuelle", 539.0, 537.7, -0.24, "OK"],
    )

    mesures = get_mesures(conn, "run1")

    assert len(mesures) == 1
    assert mesures[0].field_id == "production_totale_annuelle"
    assert mesures[0].status == "OK"


def test_get_lignee_filters_by_run_and_field(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_run(conn, "run1", "2026-12-06T10:00:00")
    conn.execute(
        "INSERT INTO lignee (run_id, field_id, method, page_number, raw_value, source_excerpt, accepted) "
        "VALUES (?, ?, 'regex', ?, ?, ?, TRUE)",
        ["run1", "production_totale_annuelle", 7, "539,0", "x"],
    )
    conn.execute(
        "INSERT INTO lignee (run_id, field_id, method, page_number, raw_value, source_excerpt, accepted) "
        "VALUES (?, ?, 'llm', ?, ?, ?, FALSE)",
        ["run1", "production_totale_annuelle", 4, "449,2", "y"],
    )

    lignee = get_lignee(conn, "run1", "production_totale_annuelle")

    assert [(row.method, row.page_number) for row in lignee] == [("llm", 4), ("regex", 7)]


def test_get_revue_returns_rows_for_the_given_run(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_run(conn, "run1", "2026-12-06T10:00:00")
    conn.execute(
        "INSERT INTO revue (run_id, field_id, reason, details, flagged_at) VALUES (?, ?, ?, ?, ?)",
        [
            "run1",
            "production_totale_annuelle",
            "llm_ambiguous_across_pages",
            "{}",
            "2026-12-06T10:00:00",
        ],
    )

    revue = get_revue(conn, "run1")

    assert len(revue) == 1
    assert revue[0].reason == "llm_ambiguous_across_pages"


def test_mesures_over_time_joins_runs_and_mesures_ordered_by_date(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")
    _seed_run(conn, "run1", "2026-12-06T10:00:00")
    _seed_run(conn, "run2", "2026-12-06T11:00:00")
    conn.execute(
        "INSERT INTO mesures (run_id, field_id, pdf_value, csv_value, relative_diff_pct, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ["run1", "a", None, 1.0, None, "OK"],
    )
    conn.execute(
        "INSERT INTO mesures (run_id, field_id, pdf_value, csv_value, relative_diff_pct, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        ["run2", "a", None, 1.0, None, "NON_RESOLU"],
    )

    df = mesures_over_time(conn)

    assert list(df["status"]) == ["OK", "NON_RESOLU"]
    assert list(df["field_id"]) == ["a", "a"]
