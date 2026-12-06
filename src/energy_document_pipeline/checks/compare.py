from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ComparisonResult:
    field_id: str
    pdf_value: float | None
    csv_value: float
    relative_diff_pct: float | None
    status: str  # "OK" | "DOUTEUX" | "NON_RESOLU"


def compare(
    field_id: str, pdf_value: float, csv_value: float, tolerance_pct: float
) -> ComparisonResult:
    relative_diff_pct = 100 * (csv_value - pdf_value) / pdf_value
    status = "OK" if abs(relative_diff_pct) <= tolerance_pct else "DOUTEUX"
    return ComparisonResult(
        field_id=field_id,
        pdf_value=pdf_value,
        csv_value=csv_value,
        relative_diff_pct=relative_diff_pct,
        status=status,
    )


def unresolved(field_id: str, csv_value: float) -> ComparisonResult:
    return ComparisonResult(
        field_id=field_id,
        pdf_value=None,
        csv_value=csv_value,
        relative_diff_pct=None,
        status="NON_RESOLU",
    )
