from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import duckdb
import pandas as pd


@dataclass
class RunSummary:
    run_id: str
    started_at: datetime
    llm_model: str


@dataclass
class MesureRow:
    field_id: str
    pdf_value: float | None
    csv_value: float
    relative_diff_pct: float | None
    status: str


@dataclass
class LigneeRow:
    method: str
    page_number: int
    raw_value: str
    source_excerpt: str
    accepted: bool


@dataclass
class RevueRow:
    field_id: str
    reason: str
    details: str
    flagged_at: datetime


def list_runs(conn: duckdb.DuckDBPyConnection) -> list[RunSummary]:
    rows = conn.execute(
        "SELECT run_id, started_at, llm_model FROM runs ORDER BY started_at DESC"
    ).fetchall()
    return [RunSummary(run_id=r[0], started_at=r[1], llm_model=r[2]) for r in rows]


def get_mesures(conn: duckdb.DuckDBPyConnection, run_id: str) -> list[MesureRow]:
    rows = conn.execute(
        "SELECT field_id, pdf_value, csv_value, relative_diff_pct, status "
        "FROM mesures WHERE run_id = ? ORDER BY field_id",
        [run_id],
    ).fetchall()
    return [MesureRow(*r) for r in rows]


def get_lignee(conn: duckdb.DuckDBPyConnection, run_id: str, field_id: str) -> list[LigneeRow]:
    rows = conn.execute(
        "SELECT method, page_number, raw_value, source_excerpt, accepted "
        "FROM lignee WHERE run_id = ? AND field_id = ? ORDER BY method, page_number",
        [run_id, field_id],
    ).fetchall()
    return [LigneeRow(*r) for r in rows]


def get_revue(conn: duckdb.DuckDBPyConnection, run_id: str) -> list[RevueRow]:
    rows = conn.execute(
        "SELECT field_id, reason, details, flagged_at FROM revue WHERE run_id = ? "
        "ORDER BY field_id",
        [run_id],
    ).fetchall()
    return [RevueRow(*r) for r in rows]


def mesures_over_time(conn: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return conn.sql(
        """
        SELECT r.started_at, m.field_id, m.status
        FROM mesures m
        JOIN runs r ON r.run_id = m.run_id
        ORDER BY r.started_at
        """
    ).df()
