from energy_document_pipeline.ingest.text_fields import (
    REGEX_COVERED_FIELD_IDS,
    match_fields_in_text,
)


def test_match_fields_in_text_finds_production_totale() -> None:
    text = "Production totale : 539,0 TWh Légende : Filière"

    found = match_fields_in_text(text)

    assert found["production_totale_annuelle"] == ("539,0", "Production totale : 539,0 TWh")
    assert "part_nucleaire_production" not in found


def test_match_fields_in_text_finds_part_nucleaire() -> None:
    text = "Nucléaire\n361,7 TWh / 67,1 %"

    found = match_fields_in_text(text)

    assert found["part_nucleaire_production"] == ("67,1", "Nucléaire\n361,7 TWh / 67,1 %")
    assert "production_totale_annuelle" not in found


def test_match_fields_in_text_finds_both() -> None:
    text = "Nucléaire\n0,08 TWh / 80,0 %\n\nProduction totale : 0,1 TWh"

    found = match_fields_in_text(text)

    assert found["production_totale_annuelle"] == ("0,1", "Production totale : 0,1 TWh")
    assert found["part_nucleaire_production"] == ("80,0", "Nucléaire\n0,08 TWh / 80,0 %")


def test_match_fields_in_text_finds_nothing_in_unrelated_text() -> None:
    found = match_fields_in_text("Ceci est un texte sans rapport.")

    assert found == {}


def test_regex_covered_field_ids_contains_the_two_phase1_fields() -> None:
    assert REGEX_COVERED_FIELD_IDS == frozenset(
        {"production_totale_annuelle", "part_nucleaire_production"}
    )
