# energy-document-pipeline

A personal project on public French power-system data: an ingestion and quality-control
chain for heterogeneous technical documents (PDF reports, Excel/CSV files) from RTE and
ODRÉ, with full traceability from each loaded value back to its source file, page and
extracted text.

**Status: phase 3 of 5** — a minimal end-to-end chain (one digital PDF + one CSV), a
digital/scanned OCR router, and generic LLM-based field extraction, proven before
extending to a DuckDB warehouse and a Streamlit interface. See `docs/decisions/` for the
reasoning behind each decision and `PROJECT_NOTES.md` for the current state and known
limitations.

## What it does today

Downloads RTE's 2024 "Bilan électrique" report and the matching éCO2mix national
dataset, extracts three headline figures from the PDF (total production, nuclear share,
wind share of production) using a local LLM (Ollama) guided by each field's name and
aliases — routing each page to digital text extraction or, if the page has no text layer,
to Tesseract OCR first — cross-checks the LLM's output against a deterministic regex
baseline on the two fields it can read, recomputes all three figures from the raw CSV,
and reports every comparison. Anything doubtful (a disagreement, a missing or non-numeric
field, or a PDF/CSV gap beyond tolerance) is appended to a human review queue instead of
being silently accepted or corrected. On this project's real document, the LLM's raw
extraction is actually wrong on all 3 fields (see `PROJECT_NOTES.md`) — demonstrating
that the review queue, not the LLM's accuracy, is what currently guarantees no bad value
reaches the report unflagged.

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
