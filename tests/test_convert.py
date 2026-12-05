import pytest

from energy_document_pipeline.standardize.convert import (
    energy_twh_from_mw_sum,
    parse_french_number,
    percentage,
)


def test_parse_french_number_with_comma_decimal() -> None:
    assert parse_french_number("539,0") == 539.0
    assert parse_french_number("67,1") == 67.1


def test_parse_french_number_strips_non_breaking_space() -> None:
    assert parse_french_number("1\xa0234,5") == 1234.5


def test_energy_twh_from_mw_sum() -> None:
    # 2 readings of 1000 MW each, 30-minute timestep -> 1000 MWh -> 0.001 TWh
    assert energy_twh_from_mw_sum(2000.0, timestep_hours=0.5) == pytest.approx(0.001)


def test_percentage() -> None:
    assert percentage(160_000.0, 200_000.0) == pytest.approx(80.0)
