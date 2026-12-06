from pathlib import Path

from energy_document_pipeline.warehouse.schema import connect

EXPECTED_TABLES = {"documents", "runs", "mesures", "lignee", "revue"}


def test_connect_creates_all_tables(tmp_path: Path) -> None:
    conn = connect(tmp_path / "warehouse.duckdb")

    tables = {row[0] for row in conn.execute("SHOW TABLES").fetchall()}

    assert tables == EXPECTED_TABLES


def test_connect_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "warehouse.duckdb"
    connect(db_path).close()

    conn = connect(db_path)

    tables = {row[0] for row in conn.execute("SHOW TABLES").fetchall()}
    assert tables == EXPECTED_TABLES
