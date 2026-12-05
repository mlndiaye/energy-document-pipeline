import pytest

from energy_document_pipeline.checks.compare import compare


def test_compare_within_tolerance_is_ok() -> None:
    result = compare(
        "production_totale_annuelle", pdf_value=539.0, csv_value=537.7, tolerance_pct=1.0
    )

    assert result.status == "OK"
    assert result.relative_diff_pct == pytest.approx(-0.241, abs=0.01)


def test_compare_outside_tolerance_is_douteux() -> None:
    result = compare(
        "consommation_totale_annuelle", pdf_value=449.2, csv_value=440.1, tolerance_pct=1.0
    )

    assert result.status == "DOUTEUX"


def test_compare_exact_match_is_ok() -> None:
    result = compare("part_nucleaire_production", pdf_value=80.0, csv_value=80.0, tolerance_pct=1.0)

    assert result.status == "OK"
    assert result.relative_diff_pct == 0.0
