from __future__ import annotations

import streamlit as st

from db import get_lignee, get_mesures, list_runs

st.title("Traçabilité")

runs = list_runs()

if not runs:
    st.info(
        "Aucun run encore. Lance-en un depuis la page Résultats ou via "
        "`uv run energy-doc-pipeline run` dans un terminal."
    )
else:
    run_options = {f"{r.started_at} ({r.run_id[:8]})": r.run_id for r in runs}
    selected_label = st.selectbox("Run", options=list(run_options.keys()))
    run_id = run_options[selected_label]

    mesures = get_mesures(run_id)
    field_id = st.selectbox("Champ", options=[m.field_id for m in mesures])

    lignee = get_lignee(run_id, field_id)
    if not lignee:
        st.info("Aucun candidat enregistré pour ce champ sur ce run.")
    else:
        st.dataframe(
            [
                {
                    "méthode": row.method,
                    "page": row.page_number,
                    "valeur": row.raw_value,
                    "accepté": row.accepted,
                }
                for row in lignee
            ],
            use_container_width=True,
        )
