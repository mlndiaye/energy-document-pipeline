from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

import httpx
import pdfplumber

from energy_document_pipeline.ingest.extract import resolve_page_text
from energy_document_pipeline.standardize.convert import parse_french_number
from energy_document_pipeline.standardize.fields import FieldDefinition

SYSTEM_PROMPT = (
    "Tu extrais des valeurs numeriques d'un texte issu d'un rapport energetique francais. "
    "Pour chaque champ demande, tu recois son unite attendue et des synonymes. "
    "found=true UNIQUEMENT si le texte contient un CHIFFRE PRECIS exprime dans l'unite "
    "attendue et explicitement associe a ce champ (une statistique cle ou une valeur de "
    "tableau, pas juste le sujet mentionne en passant). Une phrase narrative qui evoque le "
    "theme sans donner de chiffre precis pour CE champ ne compte pas : found=false dans ce "
    "cas, meme si des mots du champ ou de ses synonymes apparaissent dans le texte. Ne "
    "confonds pas un pourcentage qui concerne un autre sujet (ex: part de couverture de la "
    "consommation, part d'une autre filiere) avec le champ demande. raw_value doit etre "
    "UNIQUEMENT le nombre dans l'unite demandee pour ce champ, ecrit exactement comme dans "
    "le texte (virgule decimale francaise), SANS le symbole d'unite ni aucun autre texte. "
    "source_excerpt est le fragment de texte source qui justifie la valeur. Si absent, "
    "found=false et les autres champs sont des chaines vides."
)

OllamaClient = Callable[[str, dict], dict]


@dataclass
class LlmCandidate:
    page_number: int
    raw_value: str
    source_excerpt: str


@dataclass
class LlmFieldResult:
    field_id: str
    found: bool
    raw_value: str
    source_excerpt: str
    page_number: int | None = None
    ambiguous: bool = False
    candidates: list[LlmCandidate] = field(default_factory=list)


def _ollama_chat(host: str, payload: dict) -> dict:
    response = httpx.post(f"{host}/api/chat", json=payload, timeout=120.0)
    response.raise_for_status()
    return response.json()


def _build_schema(field_ids: list[str]) -> dict:
    field_schema = {
        "type": "object",
        "properties": {
            "found": {"type": "boolean"},
            "raw_value": {"type": "string"},
            "source_excerpt": {"type": "string"},
        },
        "required": ["found", "raw_value", "source_excerpt"],
    }
    return {
        "type": "object",
        "properties": {field_id: field_schema for field_id in field_ids},
        "required": list(field_ids),
    }


def _build_user_prompt(text: str, fields: dict[str, FieldDefinition]) -> str:
    lines = [f'Texte source:\n"{text}"\n\nChamps a chercher:']
    for field_id, field_def in fields.items():
        aliases = ", ".join(f'"{alias}"' for alias in field_def.pdf.aliases)
        line = f"- {field_id}, unite attendue: {field_def.pdf.unit} (synonymes: {aliases})"
        if field_def.pdf.description:
            line += f" — {field_def.pdf.description}"
        lines.append(line)
    return "\n".join(lines)


def _reject_hallucinated_value(result: LlmFieldResult) -> LlmFieldResult:
    if result.found and result.raw_value not in result.source_excerpt:
        return replace(result, found=False)
    return result


def extract_fields_with_llm(
    text: str,
    fields: dict[str, FieldDefinition],
    model: str,
    host: str,
    client: OllamaClient = _ollama_chat,
) -> dict[str, LlmFieldResult]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(text, fields)},
        ],
        "stream": False,
        "format": _build_schema(list(fields.keys())),
        "options": {"temperature": 0},
    }
    response = client(host, payload)
    content = json.loads(response["message"]["content"])

    return {
        field_id: _reject_hallucinated_value(
            LlmFieldResult(
                field_id=field_id,
                found=content[field_id]["found"],
                raw_value=content[field_id]["raw_value"],
                source_excerpt=content[field_id]["source_excerpt"],
            )
        )
        for field_id in fields
    }


def extract_fields_from_pdf(
    pdf_path: Path,
    fields: dict[str, FieldDefinition],
    model: str,
    host: str,
    client: OllamaClient = _ollama_chat,
) -> dict[str, LlmFieldResult]:
    candidates_by_field: dict[str, list[LlmCandidate]] = {field_id: [] for field_id in fields}

    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            page_number = index + 1
            text = resolve_page_text(pdf_path, page, page_number)
            page_results = extract_fields_with_llm(text, fields, model, host, client)

            for field_id, result in page_results.items():
                if not result.found:
                    continue
                try:
                    parse_french_number(result.raw_value)
                except ValueError:
                    continue
                candidates_by_field[field_id].append(
                    LlmCandidate(page_number, result.raw_value, result.source_excerpt)
                )

    return {
        field_id: _resolve_candidates(field_id, candidates)
        for field_id, candidates in candidates_by_field.items()
    }


def _resolve_candidates(field_id: str, candidates: list[LlmCandidate]) -> LlmFieldResult:
    if not candidates:
        return LlmFieldResult(field_id=field_id, found=False, raw_value="", source_excerpt="")

    distinct_values = {parse_french_number(c.raw_value) for c in candidates}
    if len(distinct_values) > 1:
        return LlmFieldResult(
            field_id=field_id,
            found=False,
            raw_value="",
            source_excerpt="",
            ambiguous=True,
            candidates=candidates,
        )

    first = candidates[0]
    return LlmFieldResult(
        field_id=field_id,
        found=True,
        raw_value=first.raw_value,
        source_excerpt=first.source_excerpt,
        page_number=first.page_number,
        candidates=candidates,
    )
