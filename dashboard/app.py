"""Tableau de bord du projet NASA NEX."""
from pathlib import Path

import pandas as pd
import streamlit as st

from views.atlas import atlas
from views.climat import temperatures, precipitations, secheresse
from views.enquete import correlations, apres_feu
from views.international import international
from views.vues import europe

st.set_page_config(page_title="NASA NEX | Températures et précipitations", layout="wide")
dossier = Path(__file__).resolve().parents[1] / "resultats"
mois = "Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre".split()


@st.cache_data
def lire(chemin, modification):
    return pd.read_csv(chemin)


def donnees(nom):
    chemin = dossier / f"{nom}-2005-2014.csv"
    return lire(chemin, chemin.stat().st_mtime_ns)


st.sidebar.title("NASA NEX")
st.sidebar.caption("ACCESS-CM2 · 2005 à 2014")
section = st.sidebar.radio("Sujet", ["Climat", "Incendies et satellites"])
if section == "Climat":
    page = st.sidebar.radio("Explorer", ["Températures", "Précipitations", "Sécheresse", "Atlas des températures"])
    if page == "Atlas des températures":
        atlas(dossier, mois)
    else:
        bilans = donnees("bilans")
        liste = sorted(bilans.pays.unique())
        pays = st.sidebar.selectbox("Pays ou territoire", liste, index=liste.index("Maroc"), key="pays_climat")
        st.sidebar.caption(f"{len(liste)} territoires avec au moins 20 cellules renseignées. "
                           "Les moyennes sont pondérées par la superficie.")
        st.caption("NASA NEX-GDDP-CMIP6   /   SIMULATION HISTORIQUE   /   2005 À 2014")
        if page == "Températures":
            temperatures(donnees, pays, mois)
        elif page == "Précipitations":
            precipitations(donnees, pays, mois)
        else:
            secheresse(donnees, pays, mois)
        st.sidebar.download_button("Bilans annuels · CSV", (dossier/"bilans-2005-2014.csv").read_bytes(),
                                   "bilans.csv", "text/csv")
else:
    page = st.sidebar.radio("Études complémentaires", ["Climat et feux", "Après un feu", "Huit pays", "Flux européen"])
    if page == "Climat et feux":
        correlations(donnees, mois)
    elif page == "Après un feu":
        apres_feu(dossier)
    elif page == "Huit pays":
        international(dossier, mois)
    else:
        europe()
