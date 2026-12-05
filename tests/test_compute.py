import pandas as pd
import pytest

from energy_document_pipeline.standardize.compute import compute_csv_value
from energy_document_pipeline.standardize.fields import CsvFieldSpec, FieldDefinition, PdfFieldSpec

DF = pd.DataFrame(
    {
        "nucleaire": [40000.0, 40000.0],
        "fioul": [1000.0, 1000.0],
        "charbon": [500.0, 500.0],
        "gaz": [2000.0, 2000.0],
        "eolien": [3000.0, 3000.0],
        "solaire": [1000.0, 1000.0],
        "hydraulique": [2000.0, 2000.0],
        "bioenergies": [500.0, 500.0],
    }
)

SUM_COLUMNS = [
    "fioul",
    "charbon",
    "gaz",
    "nucleaire",
    "eolien",
    "solaire",
    "hydraulique",
    "bioenergies",
]


def test_compute_csv_value_for_sum_field() -> None:
    field = FieldDefinition(
        field_id="production_totale_annuelle",
        unit_pivot="TWh",
        csv=CsvFieldSpec(unit="MW", timestep_hours=0.5, sum_columns=SUM_COLUMNS),
        pdf=PdfFieldSpec(aliases=["production totale"], unit="TWh"),
    )

    # 2 rows x 50000 MW total x 0.5h / 1e6 = 0.05 TWh
    assert compute_csv_value(field, DF) == pytest.approx(0.05)


def test_compute_csv_value_for_ratio_field() -> None:
    field = FieldDefinition(
        field_id="part_nucleaire_production",
        unit_pivot="%",
        csv=CsvFieldSpec(
            unit="MW",
            timestep_hours=0.5,
            numerator_column="nucleaire",
            denominator_columns=SUM_COLUMNS,
        ),
        pdf=PdfFieldSpec(aliases=["nucléaire"], unit="%"),
    )

    # nuclear = 80000, total = 100000 -> 80%
    assert compute_csv_value(field, DF) == pytest.approx(80.0)
