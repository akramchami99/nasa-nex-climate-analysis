"""Lecture des indicateurs nationaux préparés par Spark."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from views.formatage import COURT, fr

BLEU = "#2167ac"
ROUGE = "#c34a24"


def international(dossier, mois):
    monde = pd.read_csv(dossier / "monde-2026-12-17.csv").head(8)
    historique = pd.read_csv(dossier / "classement-2005-2014.csv")
    cycle = pd.read_csv(dossier / "pays-2005-2014.csv")
    donnees = monde[["code", "detections"]].merge(historique, on="code")
    st.caption("NASA FIRMS × NEX   /   ANALYSE INTERNATIONALE")
    st.title("Quel pays arrive en tête des détections de feu ?")
    st.write("J’ai sélectionné les huit pays avec le plus de détections thermiques MODIS dans le relevé "
             "mondial de sept jours du **10 au 17 décembre 2026**. Comment se classent ces mêmes pays "
             "sur dix ans et à surface égale ?")
    choix = st.radio("Classement", ["Relevé de 7 jours", "Total sur dix ans", "À surface égale"],
                     horizontal=True, label_visibility="collapsed")
    indicateur, unite = {
        "Relevé de 7 jours": ("detections", "détections · décembre 2026"),
        "Total sur dix ans": ("total", "détections · 2005 à 2014"),
        "À surface égale": ("par_100000", "détections pour 100 000 km² · 2005 à 2014")
    }[choix]
    tri = donnees.sort_values(indicateur, ascending=False)
    graphe, infos = st.columns([1.8, 1])
    fig = go.Figure(go.Bar(
        x=tri[indicateur], y=tri.pays, orientation="h",
        marker_color=[ROUGE] + [BLEU]*7, text=[fr(v) for v in tri[indicateur]],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{y}<br>%{text} " + unite + "<extra></extra>"))
    fig.update_layout(height=340, margin=dict(t=6, b=4, r=8, l=0),
                      xaxis=dict(visible=False, range=[0, tri[indicateur].max()*1.34]),
                      yaxis=dict(autorange="reversed", automargin=True))
    graphe.caption(unite.capitalize())
    graphe.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with infos.container(border=True):
        st.caption("PREMIER DU CLASSEMENT")
        st.subheader(tri.iloc[0].pays)
        st.write(f"**{fr(tri.iloc[0][indicateur])}** {unite}")
        if indicateur == "detections":
            st.write("Ce classement reflète une semaine de décembre. Changez de période pour voir "
                     "comment le choix de la saison influence les pays retenus.")
        else:
            premier = historique.iloc[0]
            dense = historique.loc[historique.par_100000.idxmax()]
            st.write(f"**{premier.pays}** arrive en tête en nombre brut. Pour une même superficie, "
                     f"**{dense.pays}** arrive en tête. Les grands territoires offrent plus de surface où détecter des feux.")
    st.caption("Les classements historiques portent uniquement sur les huit pays sélectionnés. "
               "Un grand feu peut produire plusieurs pixels détectés. Les sources industrielles sont possibles "
               "dans les données récentes. On ne peut pas mesurer une tendance entre ces deux périodes.")

    st.divider()
    accord = int((historique.mois_chaud == historique.mois_feux).sum())
    st.subheader("Les pics de chaleur et de détections coïncident-ils ?")
    st.write(f"Sur la période **2005 à 2014**, les deux pics tombent le même mois dans **{accord} pays sur 8**. "
             "Les cases les plus foncées indiquent la haute saison des détections de chaque pays. "
             "Le losange bleu marque son mois le plus chaud dans la simulation.")
    ordre = historique.sort_values("mois_feux")
    grille = cycle.pivot(index="pays", columns="mois", values="par_jour").loc[ordre.pays]
    relatif = grille.div(grille.max(axis=1), axis=0)
    carte = go.Figure(go.Heatmap(
        x=COURT, y=grille.index, z=relatif.values, customdata=grille.values,
        colorscale=[[0, "#fff6e8"], [.45, "#ffbd6e"], [1, "#b33116"]], zmin=0, zmax=1,
        xgap=2, ygap=2, showscale=False,
        hovertemplate="%{y} · %{x}<br>%{customdata:.2f} détections/jour<br>%{z:.0%} du pic national<extra></extra>"))
    carte.add_scatter(x=[COURT[i-1] for i in ordre.mois_chaud], y=ordre.pays, mode="markers",
                      marker=dict(symbol="diamond", size=13, color="#084984", line=dict(width=2, color="white")),
                      hovertemplate="%{y} · %{x}<br>Mois le plus chaud<extra></extra>")
    carte.update_layout(height=360, margin=dict(t=6,b=4,r=5,l=0), yaxis=dict(autorange="reversed"),
                        xaxis=dict(side="top", categoryorder="array", categoryarray=COURT),
                        showlegend=False)
    st.plotly_chart(carte, use_container_width=True, theme=None)
    st.caption("La couleur compare les mois au sein de chaque ligne. Deux cases foncées dans deux pays "
               "différents peuvent représenter des nombres de détections très différents.")

    st.subheader("Brésil et Tchad, deux calendriers opposés")
    for col, code in zip(st.columns(2), ["BRA","TCD"]):
        ligne = historique[historique.code == code].iloc[0]
        with col.container(border=True):
            st.markdown(f"**{ligne.pays}** · Pearson {fr(ligne.pearson, 2)}")
            st.write(f"Chaleur maximale en **{mois[ligne.mois_chaud-1].lower()}** · "
                     f"pic de détections en **{mois[ligne.mois_feux-1].lower()}**")
    st.write("Au Brésil, les deux courbes montent et descendent souvent ensemble. Au Tchad, les mois "
             "les plus chauds comptent généralement moins de détections. Un seuil de température unique "
             "ne rendrait pas compte de ces deux calendriers.")
    st.subheader("Explorer un pays")
    pays = st.selectbox("Pays", historique.pays.tolist())
    ligne = historique[historique.pays == pays].iloc[0]
    if ligne.code == "GIN":
        st.warning("En Guinée, les archives ne contiennent aucune ligne en juillet 2008, août 2009 "
                   "et septembre 2012. Une couverture incomplète peut réduire les moyennes.")
    detail = cycle[cycle.pays == pays].sort_values("mois")
    pic = detail[detail.mois == ligne.mois_feux].iloc[0]
    chaud = detail[detail.mois == ligne.mois_chaud].iloc[0]
    a, b, c = st.columns(3)
    a.metric("Mois le plus chaud", mois[ligne.mois_chaud-1])
    a.caption(f"{fr(chaud.tmax,1)} °C de moyenne des maximales")
    b.metric("Pic des détections", mois[ligne.mois_feux-1])
    b.caption(f"{fr(pic.par_jour,1)} détections par jour")
    c.metric("Corrélation de Pearson", fr(ligne.pearson, 2))
    c.caption("12 moyennes mensuelles par indicateur")
    if pic.mois != chaud.mois:
        st.write(f"En **{mois[int(pic.mois)-1].lower()}**, la température moyenne des maximales est "
                 f"inférieure de **{fr(chaud.tmax-pic.tmax,1)} °C** à celle du mois le plus chaud. "
                 f"On y détecte pourtant **{fr(pic.par_jour-chaud.par_jour,1)} pixels de plus par jour**.")
    else:
        st.write("Ici les pics coïncident. Cela ne permet pas de déterminer la cause des feux.")
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=.09)
    fig.add_scatter(x=COURT, y=detail.tmax, mode="lines+markers", line=dict(color=BLEU, width=3),
                    hovertemplate="%{x} · %{y:.1f} °C<extra></extra>", row=1, col=1)
    fig.add_bar(x=COURT, y=detail.par_jour, marker_color=ROUGE,
                hovertemplate="%{x} · %{y:.2f} détections/jour<extra></extra>", row=2, col=1)
    fig.update_yaxes(title_text="Maximales (°C)", row=1, col=1)
    fig.update_yaxes(title_text="Détections / jour", row=2, col=1)
    fig.update_layout(height=380, showlegend=False, margin=dict(t=15, b=10, l=5, r=5))
    st.plotly_chart(fig, use_container_width=True)
    st.info("Une saison chaude ne suffit pas à expliquer les détections. Pour tester d’autres hypothèses, "
            "il faudrait étudier la pluie, le combustible disponible, les brûlages agricoles et la couverture nuageuse.")
    with st.expander("Comment lire ces résultats ?"):
        st.write("Le classement hebdomadaire utilise le fichier mondial MODIS avec une confiance d’au moins 30. "
                 "Les frontières viennent de Natural Earth. Le classement historique utilise les archives nationales "
                 "MODIS de type 0 (feu de végétation présumé), au même seuil de confiance. "
                 "Trois mois en Guinée ne contiennent aucune ligne. On compte zéro détection enregistrée "
                 "pour ces mois sans pouvoir garantir une couverture satellite complète.")
        st.write("Spark estime la superficie de chaque pays à partir des centres de cellules de 0,25°. "
                 "Les températures NEX sont simulées, pondérées par la surface des cellules valides. "
                 "Le coefficient mesure la ressemblance entre deux cycles saisonniers sur douze mois. "
                 "Il ne mesure pas le risque de feu d’une journée ni la part du territoire brûlée.")
    st.download_button("Télécharger les 96 moyennes mensuelles",
                       (dossier / "pays-2005-2014.csv").read_bytes(), "pays.csv", "text/csv")
