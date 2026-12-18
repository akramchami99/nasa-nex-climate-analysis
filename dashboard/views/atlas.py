
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

def atlas(dossier, noms):
    mensuel = dossier / "mois-2005-2014.csv"
    annuel = dossier / "annees-2005-2014.csv"
    mois = pd.read_csv(mensuel)
    ans = pd.read_csv(annuel)
    def nombre(valeur):
        return f"{valeur:.2f}".replace(".", ",")


    st.caption("NASA NEX-GDDP-CMIP6   /   ACCESS-CM2   /   Simulation historique 2005 à 2014")
    st.title("Où fait-il au moins 35 °C ?")
    a, b, c = st.columns(3)
    annee = a.selectbox("Année", list(range(2014, 2004, -1)))
    nom = b.selectbox("Mois", noms)
    zones = {
        "Nord": (23.5, 90, "Au nord de 23,5° N, notamment en Europe et au Canada."),
        "Tropiques": (-23.5, 23.5, "Entre 23,5° S et 23,5° N, notamment en Amazonie et en Indonésie."),
        "Sud": (-60, -23.5, "De 23,5° S à 60° S, notamment en Argentine et dans le sud de l’Australie."),
    }
    couleurs = {"Nord": "#2369ac", "Sud": "#c54d24", "Tropiques": "#008477"}
    zone = c.selectbox("Zone géographique", list(zones))
    bas, haut, description = zones[zone]
    periode = f"{annee}-{noms.index(nom)+1:02d}"
    m = mois[(mois.mois == periode) & (mois.zone == zone)].iloc[0]
    an = ans[(ans.annee == annee) & (ans.zone == zone)].iloc[0]
    serie = mois[mois.mois.str.startswith(str(annee))].copy()
    serie["numero"] = serie.mois.str[-2:].astype(int)
    locale = serie[serie.zone == zone].set_index("numero")
    st.subheader(f"{zone} · {nom.lower()} {annee}")
    st.write(description)
    if zone == "Tropiques":
        st.write("Près de l’équateur, la durée du jour varie peu. Les saisons sèches et humides "
                 "peuvent davantage marquer le rythme de l’année, selon la région.")
    else:
        saisons = ["l’hiver", "le printemps", "l’été", "l’automne"]
        decalage = 2 if zone == "Sud" else 0
        saison = saisons[((noms.index(nom) + 1) // 3 + decalage) % 4]
        st.write(f"En {nom.lower()}, c’est **{saison}** dans cette zone. "
                 "L’inclinaison de la Terre inverse les saisons entre les deux hémisphères.")
    a, b, c = st.columns(3)
    a.metric("Moyenne des maximales du mois", nombre(m.tmax_moyenne_c) + " °C")
    b.metric("Surface moyenne à 35 °C ou plus", nombre(m.surface_35_pct) + " %")
    reference = mois[(mois.zone == zone) & (mois.mois.str[-2:] == periode[-2:])].tmax_moyenne_c.mean()
    c.metric(f"Écart à la moyenne de {nom.lower()} sur 2005 à 2014",
             f"{m.tmax_moyenne_c-reference:+.2f} °C".replace(".", ","),
             help="Moyenne du mois choisi moins la moyenne des dix valeurs de ce même mois dans cette zone.")
    st.caption("Chaque jour, on calcule la moyenne des températures maximales locales et la part "
               "de la surface renseignée qui atteint 35 °C. Les deux chiffres résument ensuite "
               f"les {m.jours} jours du mois. La moyenne peut rester sous 35 °C même si certaines villes dépassent ce seuil.")

    st.subheader(f"Carte des maximales moyennes · {zone} en couleur")
    with np.load(dossier / "cartes-2005-2014.npz") as cartes:
        grille = cartes[periode]
    carte = go.Figure(go.Heatmap(
        z=grille, x=np.arange(-178.75, 180, 2.5), y=np.arange(-58.75, 90, 2.5),
        zmin=-45, zmax=45, colorscale="RdYlBu_r", hoverongaps=False,
        colorbar=dict(title="°C", thickness=14),
        hovertemplate="Lat. %{y}° · Long. %{x}°<br>%{z:.1f} °C<extra></extra>"))
    for debut, fin in [(-60, bas), (haut, 90)]:
        if debut < fin:
            carte.add_hrect(y0=debut, y1=fin, fillcolor="#f5f8fc", opacity=0.78, line_width=0)
    for limite in [-23.5, 23.5]:
        carte.add_hline(y=limite, line_dash="dot", line_width=1, line_color="#334155")
    for region, (sud, nord, _) in zones.items():
        carte.add_annotation(x=-173, y=(sud+nord)/2, text=region, showarrow=False,
                             xanchor="left", bgcolor="white", borderpad=4,
                             font=dict(color=couleurs[region], size=14))
    carte.update_layout(height=440, margin=dict(t=5, b=10, l=10, r=10),
                        plot_bgcolor="#e7f2f7", xaxis=dict(dtick=60, ticksuffix="°"),
                        yaxis=dict(dtick=30, ticksuffix="°"))
    st.plotly_chart(carte, use_container_width=True, theme=None)
    st.caption("Les zones estompées sont exclues des chiffres du mois. Le bleu pâle du fond indique "
               "les données absentes. Survolez une case de 2,5° × 2,5° pour lire sa moyenne mensuelle.")

    st.subheader(f"Janvier et août dans les trois zones en {annee}")
    for colonne, region in zip(st.columns(3), zones):
        valeurs = serie[serie.zone == region].set_index("numero").tmax_moyenne_c
        ecart = valeurs[8] - valeurs[1]
        with colonne.container(border=True):
            st.markdown(f"**{region}**" + (" · zone choisie" if region == zone else ""))
            st.write(f"Janvier  **{nombre(valeurs[1])} °C**")
            st.write(f"Août  **{nombre(valeurs[8])} °C**")
            st.caption("Écart en août par rapport à janvier")
            st.subheader(f"{ecart:+.2f} °C".replace(".", ","))
    st.write("En janvier, les journées sont plus longues dans le Sud et le Soleil y monte plus haut. "
             "En août, c’est le Nord qui reçoit davantage de lumière. Les deux zones couvrent aussi "
             "des territoires différents, avec davantage de terres proches du pôle dans le Nord.")

    st.subheader(f"Les douze mois de {annee}")
    court = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
    mesure = st.radio("Comparer par mois", ["Maximales moyennes (°C)", "Surface à 35 °C ou plus (%)"],
                      horizontal=True)
    champ_mois, unite = ("tmax_moyenne_c", "°C") if mesure.startswith("Max") else ("surface_35_pct", "%")
    cycle = px.line(serie, x="numero", y=champ_mois, color="zone", markers=True,
                    labels={"numero": "", champ_mois: mesure, "zone": "Zone"},
                    color_discrete_map=couleurs)
    for ligne in cycle.data:
        ligne.line.width = 4 if ligne.name == zone else 2
        ligne.hovertemplate = "%{y:.2f} " + unite + "<extra>%{fullData.name}</extra>"
    cycle.update_xaxes(tickvals=list(range(1, 13)), ticktext=court)
    cycle.add_vline(x=noms.index(nom)+1, line_dash="dot", line_color="gray")
    cycle.update_layout(hovermode="x unified", height=370, margin=dict(t=15))
    st.plotly_chart(cycle, use_container_width=True)
    valeurs = locale[champ_mois]
    st.write(f"**{zone}** · Minimum en {noms[valeurs.idxmin()-1].lower()} "
             f"({nombre(valeurs.min())} {unite}), maximum en {noms[valeurs.idxmax()-1].lower()} "
             f"({nombre(valeurs.max())} {unite}). Le trait vertical repère le mois choisi.")

    st.divider()
    st.subheader(f"Bilan annuel · {zone} en {annee}")
    a, b, c = st.columns(3)
    a.metric("Moyenne annuelle des maximales", nombre(an.tmax_moyenne_c) + " °C")
    b.metric("Surface moyenne à 35 °C ou plus", nombre(an.surface_35_pct) + " %")
    c.metric("Jours de forte chaleur étendue", f"{an.jours_10_pct} / {an.jours}")
    st.caption("Je compte une journée lorsque 10 % ou plus de la surface renseignée atteint au moins "
               "35 °C. Ce seuil sert à comparer les zones. Il ne définit pas une canicule.")
    st.subheader("Comparaison annuelle des trois zones")
    indicateurs = {"Surface moyenne à 35 °C ou plus (%)": "surface_35_pct",
                   "Moyenne des maximales (°C)": "tmax_moyenne_c",
                   "Jours avec au moins 10 % de la zone à 35 °C ou plus": "jours_10_pct"}
    choix = st.selectbox("Indicateur", list(indicateurs))
    champ = indicateurs[choix]
    courbes = px.line(ans, x="annee", y=champ, color="zone", markers=True,
                      labels={"annee": "Année", champ: choix, "zone": "Zone"},
                      color_discrete_map=couleurs)
    courbes.update_xaxes(dtick=1)
    courbes.add_vline(x=annee, line_dash="dot", line_color="gray")
    courbes.update_layout(hovermode="x unified", margin=dict(t=15), height=370)
    st.plotly_chart(courbes, use_container_width=True)

    st.subheader(f"Extrêmes journaliers en {annee} dans la zone {zone}")
    st.write(f"La moyenne des maximales de la zone varie de **{nombre(an.min_c)} °C** "
             f"le {pd.Timestamp(an.date_min):%d/%m/%Y} à **{nombre(an.max_c)} °C** "
             f"le {pd.Timestamp(an.date_max):%d/%m/%Y}. Ces valeurs portent sur toute la zone.")
    with st.expander("D’où viennent les chiffres et comment les interpréter ?"):
        st.markdown("""
        - **Source** · [NASA NEX-GDDP-CMIP6](https://www.nccs.nasa.gov/data-collections/nex-gddp-cmip6/).
          Les valeurs proviennent d’une simulation historique du modèle ACCESS-CM2.
          Elles peuvent différer des observations d’une station météo.
        - **Calcul** · PySpark lit les dix fichiers annuels depuis HDFS. Pour chaque jour,
          il convertit les maximales en degrés Celsius et pondère les cellules de 0,25° par
          le cosinus de leur latitude, car leur surface diminue vers les pôles.
          Seules les cellules renseignées comptent. Chaque jour a le même poids dans la moyenne.
        - **Surface** · Une moyenne mensuelle de 20 % peut correspondre à différentes régions
          d’un jour à l’autre. La carte regroupe 100 cellules par case et représente la
          température moyenne. Les dépassements de 35 °C sont calculés avant ce regroupement.
        - **Limites** · La grille s’arrête à 60° S. Une seule simulation sur dix ans ne suffit
          pas à établir une tendance climatique à long terme.
        """)
    a, b = st.columns(2)
    a.download_button("Télécharger les résultats mensuels", mensuel.read_bytes(), mensuel.name, "text/csv")
    b.download_button("Télécharger les résultats annuels", annuel.read_bytes(), annuel.name, "text/csv")
