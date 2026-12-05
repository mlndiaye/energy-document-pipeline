from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlencode

import typer

from energy_document_pipeline.checks.compare import ComparisonResult, compare
from energy_document_pipeline.collect.download import fetch_source
from energy_document_pipeline.ingest.csv_excel import load_valid_rows
from energy_document_pipeline.ingest.extract import extract_fields_auto
from energy_document_pipeline.standardize.compute import compute_csv_value
from energy_document_pipeline.standardize.convert import parse_french_number
from energy_document_pipeline.standardize.fields import load_fields

PDF_SOURCE_URL = (
    "https://assets.rte-france.com/analyse-et-donnees/2025-09/"
    "BE2024%20-%20Principaux%20R%C3%A9sultats.pdf"
)
PDF_LICENSE_NOTE = (
    "RTE, Bilan électrique 2024 - Principaux résultats. Usage à titre d'information, "
    "source citée ; redistribution de copies non autorisée par RTE."
)

CSV_BASE_URL = (
    "https://opendata.reseaux-energies.fr/api/explore/v2.1/catalog/datasets/"
    "eco2mix-national-cons-def/exports/csv"
)
CSV_QUERY = {"where": "date_heure>=date'2024-01-01' and date_heure<date'2025-01-01'"}
CSV_LICENSE_NOTE = (
    "RTE via ODRÉ (opendata.reseaux-energies.fr), données éCO2mix nationales "
    "consolidées et définitives. Licence exacte à confirmer sur la page du jeu de données."
)

DATA_DIR = Path("data")
FIELDS_PATH = Path(__file__).parent / "standardize" / "fields.yaml"

app = typer.Typer()


def build_report(
    pdf_path: Path,
    csv_path: Path,
    quarantine_path: Path,
    tolerance_pct: float = 1.0,
    fields_path: Path = FIELDS_PATH,
) -> list[ComparisonResult]:
    fields = load_fields(fields_path)
    extracted = extract_fields_auto(pdf_path)
    valid_rows = load_valid_rows(csv_path, quarantine_path)

    results = []
    for field_id, field in fields.items():
        pdf_value = parse_french_number(extracted[field_id].raw_value)
        csv_value = compute_csv_value(field, valid_rows)
        results.append(compare(field_id, pdf_value, csv_value, tolerance_pct))
    return results


@app.command()
def run(tolerance_pct: float = 1.0) -> None:
    raw_dir = DATA_DIR / "raw"

    pdf_meta = fetch_source(
        url=PDF_SOURCE_URL,
        dest_dir=raw_dir,
        filename="be2024-principaux-resultats.pdf",
        license_note=PDF_LICENSE_NOTE,
    )
    csv_meta = fetch_source(
        url=f"{CSV_BASE_URL}?{urlencode(CSV_QUERY)}",
        dest_dir=raw_dir,
        filename="eco2mix-national-2024.csv",
        license_note=CSV_LICENSE_NOTE,
    )

    results = build_report(
        pdf_path=Path(pdf_meta.local_path),
        csv_path=Path(csv_meta.local_path),
        quarantine_path=DATA_DIR / "quarantine" / "eco2mix-national-2024.csv",
        tolerance_pct=tolerance_pct,
    )

    header = f"{'champ':<30}{'valeur_pdf':>15}{'valeur_csv':>15}{'ecart_%':>10}  statut"
    typer.echo(header)
    for r in results:
        typer.echo(
            f"{r.field_id:<30}{r.pdf_value:>15.2f}{r.csv_value:>15.2f}"
            f"{r.relative_diff_pct:>10.2f}  {r.status}"
        )

    report_path = DATA_DIR / "reports" / "latest_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps([asdict(r) for r in results], indent=2, ensure_ascii=False))
    typer.echo(f"\nRapport écrit dans {report_path}")


if __name__ == "__main__":
    app()
