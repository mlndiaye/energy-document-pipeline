from __future__ import annotations

import duckdb
import pandas as pd
import streamlit as st

from energy_document_pipeline.cli import WAREHOUSE_PATH
from energy_document_pipeline.warehouse import evaluation, queries
from energy_document_pipeline.warehouse.schema import connect


@st.cache_resource
def get_connection() -> duckdb.DuckDBPyConnection:
    WAREHOUSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return connect(WAREHOUSE_PATH)


@st.cache_data
def list_runs() -> list[queries.RunSummary]:
    return queries.list_runs(get_connection())


@st.cache_data
def get_mesures(run_id: str) -> list[queries.MesureRow]:
    return queries.get_mesures(get_connection(), run_id)


@st.cache_data
def get_lignee(run_id: str, field_id: str) -> list[queries.LigneeRow]:
    return queries.get_lignee(get_connection(), run_id, field_id)


@st.cache_data
def get_revue(run_id: str) -> list[queries.RevueRow]:
    return queries.get_revue(get_connection(), run_id)


@st.cache_data
def mesures_over_time() -> pd.DataFrame:
    return queries.mesures_over_time(get_connection())


@st.cache_data
def review_rate() -> float:
    return evaluation.review_rate(get_connection())
