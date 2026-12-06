from pathlib import Path

from energy_document_pipeline.standardize.fields import load_fields

FIELDS_PATH = (
    Path(__file__).parent.parent
    / "src"
    / "energy_document_pipeline"
    / "standardize"
    / "fields.yaml"
)


def test_load_fields_parses_both_phase1_fields() -> None:
    fields = load_fields(FIELDS_PATH)

    assert set(fields.keys()) == {
        "production_totale_annuelle",
        "part_nucleaire_production",
        "part_eolien_production",
    }

    production = fields["production_totale_annuelle"]
    assert production.field_id == "production_totale_annuelle"
    assert production.unit_pivot == "TWh"
    assert production.csv.sum_columns == [
        "fioul",
        "charbon",
        "gaz",
        "nucleaire",
        "eolien",
        "solaire",
        "hydraulique",
        "bioenergies",
    ]
    assert production.csv.timestep_hours == 0.5
    assert "production totale" in production.pdf.aliases

    nuclear_share = fields["part_nucleaire_production"]
    assert nuclear_share.csv.numerator_column == "nucleaire"
    assert nuclear_share.csv.denominator_columns == production.csv.sum_columns


def test_load_fields_parses_phase3_wind_field() -> None:
    fields = load_fields(FIELDS_PATH)

    wind_share = fields["part_eolien_production"]
    assert wind_share.csv.numerator_column == "eolien"
    assert "éolien" in wind_share.pdf.aliases
