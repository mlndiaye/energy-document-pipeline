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

## Phase 3: LLM extraction as the generic, measured extraction method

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

## Phase 4: unanimous page agreement, and the DuckDB warehouse

Fixed the phase-3 page-scanning strategy: `extract_fields_from_pdf` no longer stops at
the first `found=true` answer. It scans every page, collects every numeric candidate per
field (page, value, source excerpt), and only accepts a value when **all** candidates
agree. Any disagreement marks the field `ambiguous`, keeps the full candidate list, and
routes it to the review queue (`llm_ambiguous_across_pages`) instead of guessing which
page is right — two generic page-selection heuristics (first match, number-density per
page) were tested empirically beforehand and neither reliably picked the correct page on
the real document.

Added the DuckDB warehouse (`data/warehouse.duckdb`, not committed) with 5 tables:
`documents` (deduplicated by SHA-256), `runs`, `mesures` (one row per field per run),
`lignée` (every regex/LLM candidate, accepted or not, with its page number — the full
disagreement trail), `revue`. History accumulates across runs; nothing is overwritten.
The existing JSON/JSONL report files are kept alongside the warehouse, not replaced. A
new `evaluate` command computes per-field precision, missing-value rate, and review rate
by SQL over the accumulated history.

**Measured honestly on the real document, still 0/3 fields resolved** — but the diagnosis
changed: the correct value (page 7) is always present among the collected candidates, but
13, 4, and 7 distinct candidate values respectively were collected across the document's
26 pages for the 3 fields, so the unanimous-agreement requirement rejects every field. The
review rate on this run is 100%, and per-field precision is undefined (no resolved value
yet in the accumulated history). What changed for the better: a class of error that could
previously slip through phase 3 undetected — a wrong value that is `found=true` with a
numeric `raw_value` genuinely present in its own `source_excerpt` (so the anti-hallucination
guard doesn't catch it) — is now always caught, because any other page proposing a
different value makes the field ambiguous. See
`docs/decisions/0004-llm-page-agreement-and-duckdb-warehouse.md` for the full detail.

Adds `duckdb` to the phase-1/2/3 dependencies; no new system dependency (it's a Python
library, no server to run).

## Phase 5 (current): Streamlit demo interface

Added a Streamlit UI (`app/`) reusing the existing package in-process (no subprocess,
no duplicated data access): `st.navigation`/`st.Page` across 4 pages — Résultats (run
selector, per-field table, a button to trigger a real run from the UI), Traçabilité
(full regex/LLM candidate lineage per field and run), File de revue, and Historique
(resolution-rate trend per field over time via `st.altair_chart`, global review rate).

`cli.py::run()` was refactored to extract `execute_pipeline_run()` (pure I/O
orchestration, no new decision logic), reused by both the CLI command and
`app/services.trigger_run()`, which wraps it with `httpx.HTTPError` handling so a
network or Ollama failure surfaces as a clean `st.error(...)` instead of a crash. The
regex/LLM agreement status shown in Traçabilité is derived from the `lignée` table at
display time, not persisted as a new warehouse column — it was already fully
reconstructible from existing data.

Verified end-to-end in a real browser against the real warehouse: all 4 pages render
correctly on the 2 runs already accumulated in phase 4, and a 3rd run was triggered for
real from the UI's button (local Ollama) — the cache invalidated correctly and the new
run appeared selected by default without a manual page reload. See
`docs/decisions/0005-streamlit-demo-interface.md`, including a limitation discovered
during this verification: DuckDB refuses any external connection — even read-only —
to the warehouse file while the Streamlit app holds its cached connection open.

Adds `streamlit` and `altair` (already transitive via `streamlit`, now explicit since
`app/pages/historique.py` imports it directly) to the dependencies; no new system
dependency.

## Known limitations

- Phase 1 has no persistent review queue or warehouse — a doubtful value is only
  surfaced in the CLI report and the JSON report file, not tracked over time.
- The exact open-data licence of the ODRÉ éCO2mix dataset was not conclusively confirmed
  during design; the project applies the strictest terms found (cite the source, never
  redistribute raw files) until confirmed otherwise.
- The LLM extraction's page-scanning strategy was fixed in phase 4 (unanimous agreement
  across all pages instead of stopping at the first `found=true`), but the underlying
  accuracy problem is not: on this project's one real document, every page-level
  candidate still disagrees with at least one other page for all 3 fields, so the review
  queue ends up catching all 3 fields rather than confirming them. The control works
  (zero wrong value silently accepted), but the LLM extraction itself resolves 0% of
  fields out of the box on this narrative-heavy document. See
  `docs/decisions/0004-llm-page-agreement-and-duckdb-warehouse.md`.
- With only a few accumulated runs, the warehouse's evaluation metrics (`evaluate`
  command and the Historique page) are not yet informative — per-field precision is
  undefined when no value has ever been resolved, and the review rate is binary (0% or
  100%) per field. Their value grows with the number of accumulated runs over time.
- The Streamlit app and the CLI cannot access `data/warehouse.duckdb` at the same time:
  DuckDB locks the file exclusively per process, so the CLI's `evaluate` command (or any
  other script touching the warehouse) fails while the Streamlit app is running, even
  for a read-only connection. Documented as an accepted single-user demo-tool limitation
  in `docs/decisions/0005-streamlit-demo-interface.md`, not handled.
