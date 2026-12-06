from __future__ import annotations

import streamlit as st

from db import get_revue, list_runs

st.title("File de revue")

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

    revue = get_revue(run_id)
    if not revue:
        st.success("Aucun item envoyé en revue pour ce run.")
    else:
        st.dataframe(
            [
                {
                    "champ": r.field_id,
                    "raison": r.reason,
                    "détails": r.details,
                    "horodatage": r.flagged_at,
                }
                for r in revue
            ],
            use_container_width=True,
        )
