from __future__ import annotations

from pathlib import Path

import duckdb

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    document_id   TEXT PRIMARY KEY,
    kind          TEXT,
    url           TEXT,
    local_path    TEXT,
    retrieved_at  TIMESTAMP,
    license_note  TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    run_id            TEXT PRIMARY KEY,
    started_at        TIMESTAMP,
    tolerance_pct     DOUBLE,
    llm_model         TEXT,
    llm_host          TEXT,
    pdf_document_id   TEXT REFERENCES documents(document_id),
    csv_document_id   TEXT REFERENCES documents(document_id)
);

CREATE TABLE IF NOT EXISTS mesures (
    run_id             TEXT REFERENCES runs(run_id),
    field_id           TEXT,
    pdf_value          DOUBLE,
    csv_value          DOUBLE,
    relative_diff_pct  DOUBLE,
    status             TEXT
);

CREATE TABLE IF NOT EXISTS lignee (
    run_id          TEXT REFERENCES runs(run_id),
    field_id        TEXT,
    method          TEXT,
    page_number     INTEGER,
    raw_value       TEXT,
    source_excerpt  TEXT,
    accepted        BOOLEAN
);

CREATE TABLE IF NOT EXISTS revue (
    run_id      TEXT REFERENCES runs(run_id),
    field_id    TEXT,
    reason      TEXT,
    details     TEXT,
    flagged_at  TIMESTAMP
);
"""


def connect(path: Path) -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(str(path))
    conn.execute(SCHEMA_SQL)
    return conn
