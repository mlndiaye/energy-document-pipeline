from __future__ import annotations

from pathlib import Path

import pandas as pd
import pandera.pandas as pa
from pandera.errors import SchemaErrors

PRODUCTION_RANGES: dict[str, tuple[float, float]] = {
    "nucleaire": (0, 70_000),
    "fioul": (0, 5_000),
    "charbon": (0, 3_000),
    "gaz": (0, 15_000),
    "eolien": (0, 25_000),
    "solaire": (0, 20_000),
    "hydraulique": (0, 25_000),
    "bioenergies": (0, 3_000),
}

REQUIRED_COLUMNS = list(PRODUCTION_RANGES.keys())

SCHEMA = pa.DataFrameSchema(
    {
        column: pa.Column(float, pa.Check.in_range(low, high), nullable=True, coerce=True)
        for column, (low, high) in PRODUCTION_RANGES.items()
    }
)


def detect_header_row(path: Path, max_scan: int = 5) -> int:
    with path.open(encoding="utf-8-sig") as f:
        for i in range(max_scan):
            line = f.readline()
            if not line:
                break
            columns = line.strip().split(";")
            if set(REQUIRED_COLUMNS).issubset(columns):
                return i
    raise ValueError(f"En-tête introuvable dans les {max_scan} premières lignes de {path}")


def load_valid_rows(csv_path: Path, quarantine_path: Path) -> pd.DataFrame:
    header_row = detect_header_row(csv_path)
    df = pd.read_csv(csv_path, sep=";", header=header_row, encoding="utf-8-sig")

    try:
        SCHEMA.validate(df, lazy=True)
        return df
    except SchemaErrors as exc:
        failures = exc.failure_cases
        bad_indices = sorted(set(failures["index"].dropna().astype(int)))

        reasons = (
            failures.assign(
                reason=lambda d: d["column"]
                + " hors plage (valeur="
                + d["failure_case"].astype(str)
                + ")"
            )
            .groupby("index")["reason"]
            .agg("; ".join)
        )

        quarantined = df.loc[bad_indices].copy()
        quarantined["reason"] = quarantined.index.map(reasons)
        quarantine_path.parent.mkdir(parents=True, exist_ok=True)
        quarantined.to_csv(quarantine_path, index=False)

        return df.drop(index=bad_indices).reset_index(drop=True)
