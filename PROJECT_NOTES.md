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

## Phase 2: OCR and digital/scanned routing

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

## Phase 3 (current): LLM extraction as the generic, measured extraction method

Added `ingest/llm_extract.py` (Ollama, `llama3.1:8b`, structured JSON output) as the
generic extraction method — it reads any field defined in `fields.yaml` via its
`field_id`/`aliases`/optional `description`/unit, without per-field regex code. The
phase-1/2 regex path is kept as a deterministic comparison baseline
(`checks/agreement.py`), not removed. A 3rd field, `part_eolien_production`, was added
with LLM-only coverage to prove the approach generalizes without new extraction code.

**Measured honestly, the raw LLM extraction accuracy on the real document is 0/3 fields
correct on the first pass**: the page-by-page scan with early exit locks onto the first
`found=true` answer, and the report's narrative pages (1-6) contain figures similar to
but different from the ones asked for (consumption instead of production, coverage rate
instead of a specific technology's share), which the model confuses before reaching
page 7 where the structured statistics — and the regex baseline — actually live. What
did work as designed: every wrong value was caught and sent to the review queue (regex
vs LLM disagreement, non-numeric value despite `found=true`, PDF/CSV tolerance exceeded)
and nothing was silently accepted or corrected; the pipeline completes without crashing.
See `docs/decisions/0003-llm-extraction-as-generic-baseline.md` for the full detail,
including a documented improvement idea (dropping the early exit) left for phase 4.

Requires a local Ollama server with `llama3.1:8b` pulled, in addition to the phase-1/2
dependencies.

## Planned scope

- Phase 4: DuckDB warehouse (documents, mesures, lineage, revue tables), evaluation
  (per-field precision, missing-value rate, review rate) — also a natural place to
  revisit the LLM page-scanning strategy (see phase 3 known limitation below).
- Phase 5: Streamlit interface (document upload, results with traceability, review
  queue).

## Known limitations

- Phase 1 has no persistent review queue or warehouse — a doubtful value is only
  surfaced in the CLI report and the JSON report file, not tracked over time.
- The exact open-data licence of the ODRÉ éCO2mix dataset was not conclusively confirmed
  during design; the project applies the strictest terms found (cite the source, never
  redistribute raw files) until confirmed otherwise.
- The LLM extraction's page-scanning strategy (stop at the first `found=true`) is too
  eager on this real document: it confuses the requested field with a similarly-themed
  but different figure found earlier in the narrative pages, well before the structured
  statistics page. On this project's one real document, the review queue ends up
  catching all 3 fields rather than confirming them — the control works, but the LLM
  extraction itself is not accurate out of the box. Not fixed in phase 3; see
  `docs/decisions/0003-llm-extraction-as-generic-baseline.md`.
