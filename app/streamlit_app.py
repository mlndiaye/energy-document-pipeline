from __future__ import annotations

import streamlit as st

st.set_page_config(page_title="Energy Document Pipeline", page_icon="⚡", layout="wide")

pages = [
    st.Page("pages/resultats.py", title="Résultats", icon="📊", default=True),
    st.Page("pages/tracabilite.py", title="Traçabilité", icon="🔍"),
    st.Page("pages/revue.py", title="File de revue", icon="📝"),
    st.Page("pages/historique.py", title="Historique", icon="📈"),
]

st.navigation(pages).run()
