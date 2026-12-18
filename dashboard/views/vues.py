from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


@st.fragment(run_every=60)
def europe():
    st.caption("EUROPE   /   FIRMS MODIS   /   KAFKA + SPARK STRUCTURED STREAMING")
    st.title("Détections thermiques récentes")
    st.write("Le producteur interroge le fichier européen des dernières 24 heures toutes les 15 minutes. "
             "Les satellites peuvent transmettre les observations avec plusieurs heures de retard.")
    fichier = Path("resultats/direct.csv")
    if not fichier.exists():
        st.info("Aucun lot local disponible. Le démarrage du flux est expliqué dans docs/FIRMS.md.")
        return
    date = pd.Timestamp(fichier.stat().st_mtime, unit="s", tz="UTC")
    st.caption(f"Dernier export Spark le {date:%d/%m/%Y à %H:%M} UTC. Mise à jour à chaque lot de nouvelles détections.")
    if pd.Timestamp.now(tz="UTC") - date > pd.Timedelta(hours=24):
        st.warning("Cet export a plus de 24 heures. Les chiffres ci-dessous sont historiques.")
    df = pd.read_csv(fichier, parse_dates=["utc","derniere"])
    if df.empty:
        st.info("Aucune détection dans les 24 heures précédant cet export.")
        return
    a, b = st.columns(2)
    a.metric("Détections sur les 24 h précédant l’export", int(df.detections.sum()))
    b.metric("Dernière acquisition (UTC)", df.derniere.max().strftime("%d/%m %H:%M"))
    fig = px.bar(df, x="utc", y="detections", labels={"utc":"Heure UTC", "detections":"Détections"},
                 color_discrete_sequence=["#d66431"])
    fig.update_traces(width=3000000)
    fig.update_layout(xaxis_range=[date-pd.Timedelta(hours=25),date], margin=dict(t=15))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Ce flux inclut tous les niveaux de confiance. Certaines sources de chaleur peuvent être industrielles. "
               "Les détections récentes n’entrent pas dans les corrélations historiques espagnoles.")
