# energy-document-pipeline

A personal project on public French power-system data: an ingestion and quality-control
chain for heterogeneous technical documents (PDF reports, Excel/CSV files) from RTE and
ODRÉ, with full traceability from each loaded value back to its source file, page and
extracted text.

**Status: phase 5 of 5 (complete)** — a minimal end-to-end chain (one digital PDF + one
CSV), a digital/scanned OCR router, generic LLM-based field extraction with unanimous
cross-page agreement, a DuckDB warehouse accumulating run history, and a Streamlit demo
interface on top of it. See `docs/decisions/` for the reasoning behind each decision and
`PROJECT_NOTES.md` for the current state and known limitations.

## What it does today

Downloads RTE's 2024 "Bilan électrique" report and the matching éCO2mix national
dataset, extracts three headline figures from the PDF (total production, nuclear share,
wind share of production) using a local LLM (Ollama) guided by each field's name and
aliases — routing each page to digital text extraction or, if the page has no text layer,
to Tesseract OCR first — cross-checks the LLM's output against a deterministic regex
baseline on the two fields it can read, recomputes all three figures from the raw CSV,
and reports every comparison. The LLM scans every page and only accepts a value when all
pages proposing a candidate agree on it; any disagreement keeps the full candidate trail
and is routed to review instead of guessing which page is right. Anything doubtful (a
disagreement, a missing or ambiguous field, or a PDF/CSV gap beyond tolerance) is
appended to a human review queue instead of being silently accepted or corrected. Every
run is also persisted into a DuckDB warehouse (`data/warehouse.duckdb`, not committed)
that accumulates history across runs, queryable via the `evaluate` command for per-field
precision, missing-value rate, and review rate. On this project's real document, the
LLM's extraction is still unresolved on all 3 fields (see `PROJECT_NOTES.md`) —
demonstrating that the review queue, not the LLM's accuracy, is what currently guarantees
no bad value reaches the report unflagged.

## Sources and licensing

- RTE, *Bilan électrique 2024 — Principaux résultats* (PDF report).
- RTE via ODRÉ, éCO2mix national dataset, consolidated and definitive data.

Raw source files are never committed to this repository; they are re-downloaded on each
run and tracked (URL, collection date, SHA-256 hash, license note) in
`data/raw/manifest.json`. RTE permits downloading, printing and using these indicators
for informational purposes provided the source is credited; redistributing copies is not
permitted, which is why raw files stay out of version control.

## Prerequisites

- `tesseract` with the French language pack, for OCR on scanned pages:
  `brew install tesseract tesseract-lang` (macOS).
- `poppler`, for PDF-to-image rendering: `brew install poppler` (macOS).
- [Ollama](https://ollama.com) running locally with the `llama3.1:8b` model pulled, for
  LLM-based field extraction: `ollama pull llama3.1:8b`. Override the host/model via
  `OLLAMA_HOST` / `OLLAMA_MODEL` in `.env` (see `.env.example`).

## Running it

```bash
uv sync --extra dev
uv run energy-doc-pipeline run
uv run energy-doc-pipeline evaluate  # metrics over all accumulated runs
```

## Interface

```bash
uv run streamlit run app/streamlit_app.py
```

Four pages, reusing the CLI's code in-process (no duplicated logic):

- **Résultats** — latest (or any past) run's per-field table, and a button to trigger a
  new run directly from the UI.
- **Traçabilité** — every regex/LLM candidate collected for a given field and run, by
  page, with its accepted/rejected status — where a page-level disagreement becomes
  visible.
- **File de revue** — every item sent to review for a given run.
- **Historique** — resolution-rate trend per field across accumulated runs, and the
  global review rate.

The app and the CLI cannot touch `data/warehouse.duckdb` at the same time (see
`PROJECT_NOTES.md`) — stop the Streamlit server before running `evaluate` or another
script against the warehouse.

## Known limitations

See `PROJECT_NOTES.md`.
