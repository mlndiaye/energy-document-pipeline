from pathlib import Path

import pandas as pd

from energy_document_pipeline.ingest.csv_excel import detect_header_row, load_valid_rows

FIXTURE_CSV = """Ceci est une ligne de preambule sans rapport;;;;;;;;
perimetre;nature;date;heure;nucleaire;fioul;charbon;gaz;eolien;solaire;hydraulique;bioenergies
France;Donnees definitives;2024-01-01;00:00;40000;1000;500;2000;3000;1000;2000;500
France;Donnees definitives;2024-01-01;00:30;;;;;;;;
France;Donnees definitives;2024-01-01;01:00;999999;1000;500;2000;3000;1000;2000;500
"""


def test_detect_header_row_skips_preamble(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")

    assert detect_header_row(csv_path) == 1


def test_load_valid_rows_quarantines_out_of_range_value(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    valid = load_valid_rows(csv_path, quarantine_path)

    assert len(valid) == 2
    assert 999999.0 not in valid["nucleaire"].tolist()

    quarantined = pd.read_csv(quarantine_path)
    assert len(quarantined) == 1
    assert quarantined.loc[0, "nucleaire"] == 999999.0
    assert "nucleaire" in quarantined.loc[0, "reason"]


def test_load_valid_rows_keeps_rows_with_nullable_gaps(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text(FIXTURE_CSV, encoding="utf-8-sig")
    quarantine_path = tmp_path / "quarantine.csv"

    valid = load_valid_rows(csv_path, quarantine_path)

    # the all-empty 00:30 row must survive validation (nullable columns), not be quarantined
    assert valid["heure"].tolist() == ["00:00", "00:30"]
