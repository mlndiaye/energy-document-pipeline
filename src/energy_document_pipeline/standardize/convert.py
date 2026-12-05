from __future__ import annotations


def parse_french_number(raw: str) -> float:
    cleaned = raw.replace("\xa0", "").replace(" ", "").replace(",", ".")
    return float(cleaned)


def energy_twh_from_mw_sum(mw_sum: float, timestep_hours: float) -> float:
    return mw_sum * timestep_hours / 1_000_000


def percentage(numerator: float, denominator: float) -> float:
    return 100 * numerator / denominator
