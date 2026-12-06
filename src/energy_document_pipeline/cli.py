from __future__ import annotations

import json
import os
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import typer
from dotenv import load_dotenv

from energy_document_pipeline.checks.agreement import AgreementResult, compare_extraction_methods
from energy_document_pipeline.checks.compare import ComparisonResult, compare, unresolved
from energy_document_pipeline.checks.review_queue import ReviewItem, write_review_queue
from energy_document_pipeline.collect.download import fetch_source
from energy_document_pipeline.ingest.csv_excel import load_valid_rows
from energy_document_pipeline.ingest.extract import extract_fields_auto
from energy_document_pipeline.ingest.llm_extract import LlmFieldResult, extract_fields_from_pdf
from energy_document_pipeline.ingest.text_fields import ExtractedValue
from energy_document_pipeline.standardize.compute import compute_csv_value
from energy_document_pipeline.standardize.convert import parse_french_number
from energy_document_pipeline.standardize.fields import load_fields
from energy_document_pipeline.warehouse.evaluation import (
    missing_value_rate,
    per_field_precision,
    review_rate,
)
from energy_document_pipeline.warehouse.load import load_run
from energy_document_pipeline.warehouse.schema import connect

load_dotenv()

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
WAREHOUSE_PATH = DATA_DIR / "warehouse.duckdb"
DEFAULT_OLLAMA_HOST = "http://localhost:11434"
DEFAULT_OLLAMA_MODEL = "llama3.1:8b"

app = typer.Typer()


@dataclass
class BuildReportResult:
    field_outcomes: list[ComparisonResult]
    agreements: list[AgreementResult]
    review_items: list[ReviewItem]
    regex_results: dict[str, ExtractedValue]
    llm_results: dict[str, LlmFieldResult]
    llm_model: str
    llm_host: str


def build_report(
    pdf_path: Path,
    csv_path: Path,
    quarantine_path: Path,
    tolerance_pct: float = 1.0,
    fields_path: Path = FIELDS_PATH,
    llm_model: str | None = None,
    llm_host: str | None = None,
    llm_client: Callable[[str, dict], dict] | None = None,
) -> BuildReportResult:
    model = llm_model or os.environ.get("OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    host = llm_host or os.environ.get("OLLAMA_HOST", DEFAULT_OLLAMA_HOST)

    fields = load_fields(fields_path)
    regex_results = extract_fields_auto(pdf_path)
    llm_kwargs = {} if llm_client is None else {"client": llm_client}
    llm_results = extract_fields_from_pdf(pdf_path, fields, model=model, host=host, **llm_kwargs)
    valid_rows = load_valid_rows(csv_path, quarantine_path)

    now = datetime.now(UTC).isoformat()
    review_items: list[ReviewItem] = []

    agreements = compare_extraction_methods(regex_results, llm_results)
    for agreement in agreements:
        if agreement.status == "DISAGREE":
            review_items.append(
                ReviewItem(
                    field_id=agreement.field_id,
                    reason="regex_llm_disagreement",
                    details={
                        "regex_value": str(agreement.regex_value),
                        "llm_value": str(agreement.llm_value),
                    },
                    flagged_at=now,
                )
            )

    field_outcomes: list[ComparisonResult] = []
    for field_id, field in fields.items():
        llm_result = llm_results.get(field_id)
        csv_value = compute_csv_value(field, valid_rows)

        if llm_result is None or not llm_result.found:
            field_outcomes.append(unresolved(field_id, csv_value))
            if llm_result is not None and llm_result.ambiguous:
                review_items.append(
                    ReviewItem(
                        field_id=field_id,
                        reason="llm_ambiguous_across_pages",
                        details={
                            "candidates": json.dumps(
                                [
                                    {"page_number": c.page_number, "raw_value": c.raw_value}
                                    for c in llm_result.candidates
                                ]
                            )
                        },
                        flagged_at=now,
                    )
                )
            else:
                review_items.append(
                    ReviewItem(
                        field_id=field_id, reason="llm_not_found", details={}, flagged_at=now
                    )
                )
            continue

        # found=True garantit raw_value numérique (invariant posé par extract_fields_from_pdf).
        pdf_value = parse_french_number(llm_result.raw_value)
        comparison = compare(field_id, pdf_value, csv_value, tolerance_pct)
        field_outcomes.append(comparison)

        if comparison.status == "DOUTEUX":
            review_items.append(
                ReviewItem(
                    field_id=field_id,
                    reason="pdf_csv_tolerance_exceeded",
                    details={"pdf_value": str(pdf_value), "csv_value": str(csv_value)},
                    flagged_at=now,
                )
            )

    return BuildReportResult(
        field_outcomes=field_outcomes,
        agreements=agreements,
        review_items=review_items,
        regex_results=regex_results,
        llm_results=llm_results,
        llm_model=model,
        llm_host=host,
    )


@dataclass
class PipelineRunResult:
    run_id: str
    report: BuildReportResult


def execute_pipeline_run(tolerance_pct: float = 1.0) -> PipelineRunResult:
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

    report = build_report(
        pdf_path=Path(pdf_meta.local_path),
        csv_path=Path(csv_meta.local_path),
        quarantine_path=DATA_DIR / "quarantine" / "eco2mix-national-2024.csv",
        tolerance_pct=tolerance_pct,
    )

    run_id = uuid.uuid4().hex
    WAREHOUSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(WAREHOUSE_PATH)
    load_run(
        conn,
        run_id=run_id,
        started_at=datetime.now(UTC).isoformat(),
        tolerance_pct=tolerance_pct,
        llm_model=report.llm_model,
        llm_host=report.llm_host,
        pdf_document=pdf_meta,
        csv_document=csv_meta,
        regex_results=report.regex_results,
        llm_results=report.llm_results,
        field_outcomes=report.field_outcomes,
        review_items=report.review_items,
    )
    conn.close()

    review_path = DATA_DIR / "review" / "review_queue.jsonl"
    write_review_queue(report.review_items, review_path)

    report_path = DATA_DIR / "reports" / "latest_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps([asdict(r) for r in report.field_outcomes], indent=2, ensure_ascii=False)
    )

    return PipelineRunResult(run_id=run_id, report=report)


@app.command()
def run(tolerance_pct: float = 1.0) -> None:
    result = execute_pipeline_run(tolerance_pct)
    report = result.report

    agreement_by_field = {a.field_id: a.status for a in report.agreements}

    header = f"{'champ':<30}{'valeur_pdf':>15}{'valeur_csv':>15}{'ecart_%':>10}  statut      accord_regex"
    typer.echo(header)
    for r in report.field_outcomes:
        accord = agreement_by_field.get(r.field_id, "-")
        pdf_str = f"{r.pdf_value:.2f}" if r.pdf_value is not None else "N/A"
        diff_str = f"{r.relative_diff_pct:.2f}" if r.relative_diff_pct is not None else "N/A"
        typer.echo(
            f"{r.field_id:<30}{pdf_str:>15}{r.csv_value:>15.2f}"
            f"{diff_str:>10}  {r.status:<10}  {accord}"
        )

    report_path = DATA_DIR / "reports" / "latest_report.json"
    typer.echo(f"\nRapport écrit dans {report_path}")
    if report.review_items:
        review_path = DATA_DIR / "review" / "review_queue.jsonl"
        typer.echo(f"{len(report.review_items)} valeur(s) envoyée(s) en revue -> {review_path}")
    else:
        typer.echo("Aucune valeur envoyée en revue.")


@app.command()
def evaluate() -> None:
    conn = connect(WAREHOUSE_PATH)
    typer.echo("Précision par champ (parmi les valeurs résolues) :")
    typer.echo(per_field_precision(conn).to_string(index=False))
    typer.echo("\nTaux de non-résolution par champ :")
    typer.echo(missing_value_rate(conn).to_string(index=False))
    typer.echo(f"\nTaux de revue global : {review_rate(conn):.1f} %")


if __name__ == "__main__":
    app()
