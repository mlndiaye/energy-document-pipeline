from __future__ import annotations

import streamlit as st

from db import get_mesures, list_runs
from services import trigger_run

st.title("Résultats")

if st.button("▶ Lancer un nouveau run"):
    with st.spinner("Exécution du pipeline en cours (peut prendre plusieurs minutes)..."):
        outcome = trigger_run()
    if outcome.success:
        st.cache_data.clear()
        st.success(f"Run {outcome.run_id} terminé.")
        st.rerun()
    else:
        st.error(f"Échec du run : {outcome.error_message}")

runs = list_runs()

if not runs:
    st.info(
        "Aucun run encore. Lance-en un ci-dessus ou via "
        "`uv run energy-doc-pipeline run` dans un terminal."
    )
else:
    run_options = {f"{r.started_at} ({r.run_id[:8]})": r.run_id for r in runs}
    selected_label = st.selectbox("Run", options=list(run_options.keys()))
    run_id = run_options[selected_label]

    mesures = get_mesures(run_id)
    rows = [
        {
            "champ": m.field_id,
            "valeur_pdf": f"{m.pdf_value:.2f}" if m.pdf_value is not None else "N/A",
            "valeur_csv": f"{m.csv_value:.2f}",
            "écart_%": f"{m.relative_diff_pct:.2f}" if m.relative_diff_pct is not None else "N/A",
            "statut": m.status,
        }
        for m in mesures
    ]
    st.dataframe(rows, use_container_width=True)
