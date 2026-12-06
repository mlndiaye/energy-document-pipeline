from __future__ import annotations

import altair as alt
import streamlit as st

from db import list_runs, mesures_over_time, review_rate

CATEGORICAL_PALETTE = [
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
]

st.title("Historique et métriques")

runs = list_runs()

if not runs:
    st.info(
        "Aucun run encore. Lance-en un depuis la page Résultats ou via "
        "`uv run energy-doc-pipeline run` dans un terminal."
    )
else:
    if len(runs) < 5:
        st.warning(
            f"Seulement {len(runs)} run(s) accumulé(s) — ces métriques deviennent "
            "significatives avec davantage d'historique (voir ADR 0004)."
        )

    st.subheader("Taux de non-résolution par champ, au fil des runs")
    df = mesures_over_time()
    df["non_résolu_%"] = (df["status"] == "NON_RESOLU").astype(int) * 100

    field_ids = sorted(df["field_id"].unique())
    colors = CATEGORICAL_PALETTE[: len(field_ids)]

    chart = (
        alt.Chart(df)
        .mark_line(point=True)
        .encode(
            x=alt.X("started_at:T", title="Run"),
            y=alt.Y("non_résolu_%:Q", title="Taux de non-résolution (%)"),
            color=alt.Color(
                "field_id:N",
                scale=alt.Scale(domain=field_ids, range=colors),
                legend=alt.Legend(title="Champ"),
            ),
            tooltip=["started_at:T", "field_id:N", "non_résolu_%:Q"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.subheader("Taux de revue global")
    st.metric("Taux de revue", f"{review_rate():.1f} %")
