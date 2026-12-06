from __future__ import annotations

import duckdb
import pandas as pd


def per_field_precision(conn: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return conn.sql(
        """
        SELECT field_id,
               100.0 * COUNT(*) FILTER (WHERE status = 'OK')
                     / COUNT(*) FILTER (WHERE status IN ('OK', 'DOUTEUX')) AS precision_pct
        FROM mesures
        GROUP BY field_id
        ORDER BY field_id
        """
    ).df()


def missing_value_rate(conn: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return conn.sql(
        """
        SELECT field_id,
               100.0 * COUNT(*) FILTER (WHERE status = 'NON_RESOLU') / COUNT(*) AS missing_rate_pct
        FROM mesures
        GROUP BY field_id
        ORDER BY field_id
        """
    ).df()


def review_rate(conn: duckdb.DuckDBPyConnection) -> float:
    result = conn.sql(
        """
        SELECT 100.0 * COUNT(*) FILTER (
                   WHERE EXISTS (
                       SELECT 1 FROM revue r
                       WHERE r.run_id = mesures.run_id AND r.field_id = mesures.field_id
                   )
               ) / COUNT(*) AS review_rate_pct
        FROM mesures
        """
    ).df()
    return result["review_rate_pct"].iloc[0]
