# energy-document-pipeline

A personal project on public French power-system data: an ingestion and quality-control
chain for heterogeneous technical documents (PDF reports, Excel/CSV files) from RTE and
ODRÉ, with full traceability from each loaded value back to its source file, page and
extracted text.

**Status: phase 2 of 5** — a minimal end-to-end chain (one digital PDF + one CSV) plus a
digital/scanned OCR router, proven before extending to LLM-based extraction, a DuckDB
warehouse and a Streamlit interface. See `docs/decisions/` for the reasoning behind each
decision and `PROJECT_NOTES.md` for the current state and known limitations.

## What it does today

Downloads RTE's 2024 "Bilan électrique" report and the matching éCO2mix national
dataset, extracts two headline figures from the PDF (total production, nuclear share of
production) — routing each page to digital text extraction or, if the page has no text
layer, to Tesseract OCR — recomputes the same two figures from the raw CSV, and reports
both the comparison and the measured gap — without ever silently correcting a doubtful
value.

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
uv run energy-doc-pipeline
```

## Known limitations

See `PROJECT_NOTES.md`.
