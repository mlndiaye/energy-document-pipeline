from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class CsvFieldSpec(BaseModel):
    unit: str
    timestep_hours: float
    sum_columns: list[str] | None = None
    numerator_column: str | None = None
    denominator_columns: list[str] | None = None


class PdfFieldSpec(BaseModel):
    aliases: list[str]
    unit: str
    description: str | None = None


class FieldDefinition(BaseModel):
    field_id: str
    unit_pivot: str
    csv: CsvFieldSpec
    pdf: PdfFieldSpec


def load_fields(path: Path) -> dict[str, FieldDefinition]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {field_id: FieldDefinition(field_id=field_id, **spec) for field_id, spec in raw.items()}
