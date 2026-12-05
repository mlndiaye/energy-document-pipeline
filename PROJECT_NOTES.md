# Project: energy-document-pipeline

Ingestion and quality-control chain for public technical documents (PDF reports,
Excel/CSV files) on the French power system — see `docs/decisions/` for the reasoning
behind each decision.

## Goal

Extract figures from heterogeneous public documents (RTE/ODRÉ/ENTSO-E PDF reports and
structured datasets), standardize units and field names, cross-check PDF figures against
structured datasets used as ground truth, and load everything into a warehouse with full
lineage — without ever silently correcting a doubtful value.

## Phase 1: minimal end-to-end chain

One PDF (`BE2024 - Principaux Résultats`, RTE) and one CSV (éCO2mix national consolidated
and definitive, 2024, via ODRÉ), compared on two fields: total annual production (TWh)
and the nuclear share of production (%). No OCR, no LLM, no DuckDB warehouse yet — see
`docs/decisions/0001-choix-sources-et-base-legale.md` for why these two fields and not
total consumption.

Verified end-to-end against live sources: production totale recalculated at 537.67 TWh
vs 539.0 TWh in the PDF (-0.25%), nuclear share at 67.27% vs 67.1% (0.26%) — both well
inside the ±1% tolerance.

## Phase 2 (current): OCR and digital/scanned routing

Added a second extraction path (`ingest/pdf_ocr.py`, Tesseract via `pytesseract` +
`pdf2image`) and an automatic router (`ingest/extract.py`) that picks the digital or OCR
path per page based on whether `pdfplumber` finds a native text layer. Proven on a
deliberately degraded synthetic page (grayscale, 2° rotation, Gaussian blur radius 1.0,
Gaussian noise σ=10) embedded as an image-only PDF page — `pdfplumber` genuinely finds no
text on it, Tesseract recovers the original text exactly, and the OCR-extracted values
pass the same PDF/CSV comparison as phase 1. See
`docs/decisions/0002-ocr-degraded-page-and-router.md`.

Requires `tesseract` + `tesseract-lang` (Homebrew) in addition to the phase-1 Python
dependencies.

## Planned scope

- Phase 3: LLM-based extraction with an imposed JSON schema, extended standardization and
  controls, human review queue.
- Phase 4: DuckDB warehouse (documents, mesures, lineage, revue tables), evaluation
  (per-field precision, missing-value rate, review rate).
- Phase 5: Streamlit interface (document upload, results with traceability, review
  queue).

## Known limitations

- Phase 1 has no persistent review queue or warehouse — a doubtful value is only
  surfaced in the CLI report and the JSON report file, not tracked over time.
- The exact open-data licence of the ODRÉ éCO2mix dataset was not conclusively confirmed
  during design; the project applies the strictest terms found (cite the source, never
  redistribute raw files) until confirmed otherwise.
