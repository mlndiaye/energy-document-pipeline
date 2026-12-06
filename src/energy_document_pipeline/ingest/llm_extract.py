from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

import httpx
import pdfplumber

from energy_document_pipeline.ingest.extract import resolve_page_text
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
class LlmFieldResult:
    field_id: str
    found: bool
    raw_value: str
    source_excerpt: str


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
    for field_id, field in fields.items():
        aliases = ", ".join(f'"{alias}"' for alias in field.pdf.aliases)
        line = f"- {field_id}, unite attendue: {field.pdf.unit} (synonymes: {aliases})"
        if field.pdf.description:
            line += f" — {field.pdf.description}"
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
    results: dict[str, LlmFieldResult] = {}

    with pdfplumber.open(pdf_path) as pdf:
        for index, page in enumerate(pdf.pages):
            remaining = {
                field_id: field
                for field_id, field in fields.items()
                if field_id not in results or not results[field_id].found
            }
            if not remaining:
                break

            page_number = index + 1
            text = resolve_page_text(pdf_path, page, page_number)
            page_results = extract_fields_with_llm(text, remaining, model, host, client)

            for field_id, result in page_results.items():
                if result.found or field_id not in results:
                    results[field_id] = result

    return results
