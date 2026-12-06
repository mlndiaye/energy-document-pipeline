import json
from pathlib import Path

from energy_document_pipeline.checks.review_queue import ReviewItem, write_review_queue


def test_write_review_queue_creates_jsonl(tmp_path: Path) -> None:
    path = tmp_path / "review" / "review_queue.jsonl"
    items = [
        ReviewItem(
            field_id="production_totale_annuelle",
            reason="pdf_csv_tolerance_exceeded",
            details={"pdf_value": "539.0", "csv_value": "550.0"},
            flagged_at="2026-12-05T10:00:00+00:00",
        )
    ]

    write_review_queue(items, path)

    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    parsed = json.loads(lines[0])
    assert parsed["field_id"] == "production_totale_annuelle"
    assert parsed["reason"] == "pdf_csv_tolerance_exceeded"


def test_write_review_queue_appends_without_overwriting(tmp_path: Path) -> None:
    path = tmp_path / "review_queue.jsonl"
    first_item = [ReviewItem(field_id="a", reason="llm_not_found", details={}, flagged_at="t1")]
    second_item = [
        ReviewItem(field_id="b", reason="regex_llm_disagreement", details={}, flagged_at="t2")
    ]

    write_review_queue(first_item, path)
    write_review_queue(second_item, path)

    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["field_id"] == "a"
    assert json.loads(lines[1])["field_id"] == "b"


def test_write_review_queue_does_nothing_for_empty_list(tmp_path: Path) -> None:
    path = tmp_path / "review_queue.jsonl"

    write_review_queue([], path)

    assert not path.exists()
