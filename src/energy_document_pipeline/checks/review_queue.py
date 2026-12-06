from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class ReviewItem:
    field_id: str
    reason: str  # "llm_not_found" | "llm_ambiguous_across_pages" | "regex_llm_disagreement" | "pdf_csv_tolerance_exceeded"
    details: dict[str, str]
    flagged_at: str


def write_review_queue(items: list[ReviewItem], path: Path) -> None:
    if not items:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")
