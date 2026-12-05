from __future__ import annotations

import pandas as pd

from energy_document_pipeline.standardize.convert import energy_twh_from_mw_sum, percentage
from energy_document_pipeline.standardize.fields import FieldDefinition


def compute_csv_value(field: FieldDefinition, df: pd.DataFrame) -> float:
    csv_spec = field.csv

    if csv_spec.sum_columns is not None:
        total_mw = df[csv_spec.sum_columns].sum().sum()
        return energy_twh_from_mw_sum(total_mw, csv_spec.timestep_hours)

    if csv_spec.numerator_column is not None and csv_spec.denominator_columns is not None:
        numerator_mw = df[csv_spec.numerator_column].sum()
        denominator_mw = df[csv_spec.denominator_columns].sum().sum()
        return percentage(numerator_mw, denominator_mw)

    raise ValueError(f"Configuration CSV incomplète pour le champ '{field.field_id}'")
