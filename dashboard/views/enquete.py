"""Analyses complémentaires. Les feux observés restent distincts du climat simulé."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from views.formatage import COURT, fr

BLEU = "#16728f"
ORANGE = "#ce5027"


def periodes(lire, pays):
    table = lire("periodes-feux").sort_values("part_sec")
    ligne = table[table.pays == pays].iloc[0]

    def dates(m):
        return COURT[int(m)-1] + " à " + COURT[(int(m)+1) % 12].lower()

    st.subheader("Quelle période concentre le plus de détections ?")
    st.write("Pour chaque pays, on cherche les trois mois consécutifs les plus secs et les trois "
             "plus chauds dans la simulation. On regarde ensuite quelle part des détections FIRMS "
             "tombe dans chaque période.")
    a, b = st.columns(2)
    for col, cle, nom in [(a, "sec", "Période sèche"), (b, "chaud", "Période chaude")]:
        with col.container(border=True):
            st.metric(nom + " · " + dates(ligne["debut_"+cle]), fr(ligne["part_"+cle], 1) + " %")
            st.write(f"Détections par jour par rapport aux neuf autres mois · **× {fr(ligne['ratio_'+cle],2)}**")
            st.caption(f"Taux supérieur au reste de l’année dans {int(ligne['ans_'+cle])} "
                       f"année(s) sur {int(ligne.annees)} années complètes.")
    fig = go.Figure()
    for cle, nom, couleur in [("sec", "Trois mois les plus secs", BLEU),
                              ("chaud", "Trois mois les plus chauds", ORANGE)]:
        fig.add_bar(y=table.pays, x=table["part_"+cle], orientation="h", name=nom,
                    marker_color=couleur, customdata=table["debut_"+cle].map(dates),
                    hovertemplate="%{y} · %{customdata} · %{x:.1f} %<extra></extra>")
    fig.add_vline(x=25, line_dash="dot", line_color="#888")
    fig.update_xaxes(range=[0,100], ticksuffix="%")
    fig.update_layout(height=390, barmode="group", legend=dict(orientation="h", y=1.03),
                      margin=dict(t=10,b=10,l=10,r=10))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Le repère à 25 % correspond à trois mois sur douze. Les périodes peuvent se chevaucher. "
               "Au Brésil, août et septembre appartiennent aux deux. Les parts ne s’additionnent pas.")
    plus = int((table.part_sec > table.part_chaud).sum())
    st.info(f"Dans {plus} pays sur {len(table)}, la période la plus sèche regroupe davantage de "
            "détections que la période la plus chaude. Le Brésil fait exception.")
    st.download_button("Exporter les périodes", table.to_csv(index=False), "periodes-feux.csv", "text/csv")


def decalages(lire, code):
    table = lire("decalages")
    lignes = table[table.code == code].sort_values("decalage")
    st.subheader("Et les conditions des mois précédents ?")
    st.write("On compare les écarts de détections par jour aux écarts climatiques du même mois, "
             "puis des trois mois précédents. Chaque écart est calculé par rapport au même mois du calendrier.")
    champs = ["temperature", "manque_pluie", "deficit_3", "chaud_sec"]
    fig = go.Figure(go.Heatmap(
        z=lignes[champs].to_numpy().T, x=["Même mois", "1 mois avant", "2 mois avant", "3 mois avant"],
        y=["Maximales", "Manque de pluie", "Déficit sur 3 mois", "Jours chauds et secs"],
        colorscale="RdBu_r", zmin=-1, zmax=1, texttemplate="%{z:.2f}", xgap=2, ygap=2,
        colorbar=dict(title="r", thickness=12), hovertemplate="%{y} · %{x}<br>r = %{z:.2f}<extra></extra>"))
    fig.update_layout(height=260, margin=dict(t=10,b=10,l=10,r=10), yaxis_autorange="reversed")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Les quatre colonnes utilisent les mêmes {int(lignes.n.iloc[0])} mois de détections "
               "à partir de juin 2005. Pour des feux en septembre, la case « Déficit sur 3 mois » "
               "deux mois avant utilise mai, juin et juillet. La dernière ligne mesure la proportion "
               "de journées à 35 °C ou plus avec moins de 1 mm de pluie.")
    st.write("Deux mois avant les détections, le lien avec les journées chaudes et sèches est positif "
             "au Soudan du Sud et négatif au Nigeria. Aucun délai commun ne ressort clairement des huit pays.")
    st.caption("Avec 128 comparaisons, certaines valeurs peuvent ressortir par hasard. "
               "La simulation historique ne permet pas de prévoir les dates réelles des feux.")
    st.download_button("Exporter les décalages", table.to_csv(index=False), "decalages.csv", "text/csv")


def correlations(lire, mois):
    st.caption("NASA NEX × FIRMS   /   2005 À 2014")
    st.title("Les détections suivent-elles la chaleur ou la saison sèche ?")
    st.write("Pour chaque pays, on compare les douze mois moyens de la décennie. "
             "La température et les précipitations viennent du modèle ACCESS-CM2. "
             "Les détections sont des pixels observés par les satellites, plusieurs pouvant appartenir au même feu.")
    liens = lire("liens-feux")
    champs = {"r_tmax": "Maximales", "r_chaud_pct": "Surface ≥ 35 °C",
              "r_ecart_sec": "Saison sèche", "r_chaud_sec": "Jours chauds et secs"}
    tableau = liens.set_index("pays")[list(champs)].rename(columns=champs).sort_index()
    pays = st.selectbox("Examiner un pays", tableau.index.tolist(), index=tableau.index.tolist().index("Brésil"))
    vue = st.radio("Comparaison", ["Périodes de trois mois", "Cycles et écarts", "Mois précédents"], horizontal=True)
    if vue == "Périodes de trois mois":
        periodes(lire, pays)
        if pays == "Guinée":
            st.caption("Trois mois manquent dans les archives. Le test annuel utilise les sept années complètes.")
        return
    if vue == "Mois précédents":
        decalages(lire, liens.loc[liens.pays == pays, "code"].iloc[0])
        return
    fig = go.Figure(go.Heatmap(z=tableau.values, y=tableau.index, x=tableau.columns,
                    texttemplate="%{z:.2f}", colorscale="RdBu_r", zmin=-1,zmax=1,
                    colorbar=dict(title="r", thickness=12),xgap=2,ygap=2,
                    hovertemplate="%{y} · %{x}<br>Pearson %{z:.2f}<extra></extra>"))
    fig.update_layout(height=390,margin=dict(t=10,b=10,l=10,r=10),xaxis=dict(side="top"))
    st.plotly_chart(fig,use_container_width=True)
    st.caption("En rouge, les détections par jour augmentent plutôt avec l’indicateur. En bleu, elles "
               "diminuent. Une case vide indique une corrélation non définie. La saison sèche représente "
               "l’écart entre les précipitations journalières moyennes de l’année et celles du mois. "
               "Un jour chaud et sec réunit au même endroit au moins 35 °C et moins de 1 mm.")
    ligne = liens[liens.pays == pays].iloc[0]
    cycle = lire("saisons-climat")
    t = cycle[cycle.pays == pays].sort_values("mois")
    pic = t.loc[t.feux_jour.idxmax()]
    st.write(f"En **{mois[int(pic.mois)-1].lower()}**, le maximum atteint **{fr(pic.feux_jour,1)} détections "
             f"par jour**. La température maximale moyenne simulée est de **{fr(pic.tmax,1)} °C** et le "
             f"cumul moyen de précipitations de **{fr(pic.pluie)} mm** pour ce mois.")
    fig = go.Figure()
    for c, titre, couleur in [("tmax","Maximales (°C)",ORANGE),("mm_jour","Eau (mm/jour)",BLEU),
                               ("feux_jour","Détections par jour","#6552a2")]:
        amplitude = t[c].max()-t[c].min()
        if amplitude > 0:
            fig.add_scatter(x=COURT, y=(t[c]-t[c].min())/amplitude, customdata=t[c],
                            name=titre, mode="lines+markers", line=dict(color=couleur,width=3),
                            hovertemplate="%{customdata:.2f}")
    fig.update_layout(height=350,hovermode="x unified", margin=dict(t=10,l=10,b=10,r=10),
                      legend=dict(orientation="h",y=1.04), yaxis=dict(tickvals=[0,1],ticktext=["Min.","Max."]))
    st.plotly_chart(fig,use_container_width=True)
    st.caption("Chaque courbe est ramenée à sa propre échelle pour comparer les dates des pics. "
               "Le survol affiche les unités d’origine.")
    if pays == "Guinée":
        st.warning("Trois mois sans ligne FIRMS sont exclus ici. Le classement historique de la rubrique "
                   "Huit pays les compte comme zéro détection enregistrée.")
    st.subheader("Que reste-t-il une fois la saison retirée ?")
    st.write("Une saison habituellement sèche est différente d’un manque de pluie inhabituel. "
             "Pour ce second test, on retire le cycle mensuel moyen des détections. On compare les écarts "
             "à la température du mois et au déficit de pluie sur trois mois, chacun par rapport à sa référence.")
    a,b = st.columns(2)
    a.metric("Écarts de détections et de température",fr(ligne.r_anomalie_t,2))
    b.metric("Écarts de détections et déficit sur trois mois",fr(ligne.r_deficit_3,2))
    st.info(f"Dans les {len(liens)} pays, la corrélation entre saison sèche et détections va de "
            f"{fr(liens.r_ecart_sec.min(),2)} à {fr(liens.r_ecart_sec.max(),2)}. "
            f"Pour les écarts de détections et le déficit sur trois mois, elle va de "
            f"{fr(liens.r_deficit_3.min(),2)} à {fr(liens.r_deficit_3.max(),2)}. "
            "Les feux suivent souvent la saison sèche. Un déficit inhabituel sur trois mois "
            "explique peu les variations autour de cette saison dans les séries comparées.")
    st.warning(f"Test exploratoire sur {int(ligne.n_ecarts)} dates mensuelles. Le modèle ne reproduit pas "
               "la météo réelle d’un mois donné. Ces coefficients ne valident pas une prévision des feux "
               "et ne permettent pas d’en identifier les causes.")
    st.download_button("Exporter les corrélations",liens.to_csv(index=False),"liens-feux.csv","text/csv")


def apres_feu(dossier):
    st.caption("ÉTUDE LOCALE   /   MODIS   /   JUILLET 2005")
    st.title("Après le feu, la surface se réchauffe-t-elle ?")
    st.write("Autour de 39,6° N et 5,4° O en Espagne, je compare les mêmes pixels avant et après le feu. "
             "Les mesures viennent de MODIS. La température de surface de jour diffère de la température de l’air de NEX.")
    resume = pd.read_csv(dossier / "modis-comparaison.csv")
    serie = pd.read_csv(dossier / "modis-annuel.csv")
    avant = resume[resume.periode=="avant"].set_index("zone")
    apres = resume[resume.periode=="apres"].set_index("zone")
    delta = apres[["arbres", "sol"]] - avant[["arbres", "sol"]]
    ecart = delta.loc["Brûlé"] - delta.loc["Voisin"]
    st.write(f"On compare **{int(avant.loc['Brûlé','pixels'])} pixels brûlés** et "
             f"**{int(avant.loc['Voisin','pixels'])} pixels voisins** sans brûlage détecté ce mois-là. "
             "La référence couvre 2002 à 2004 et la période suivante 2006 à 2008. L’année du feu est exclue.")
    a,b = st.columns(2)
    a.metric("Perte supplémentaire de couvert arboré", fr(-ecart.arbres,2)+" points")
    b.metric("Réchauffement supplémentaire de la surface", "+"+fr(ecart.sol,2)+" °C")
    st.caption("On retire le changement moyen des voisins à celui des pixels brûlés. "
               "Les deux chiffres décrivent l’écart entre les groupes.")
    brut = pd.read_csv(dossier / "modis-pixels.csv")
    grille = brut.pivot(index=["pixel","zone","ligne","colonne"],columns=["champ","annee"],values="valeur")
    variations = pd.DataFrame({
        c: grille[c][[2006,2007,2008]].mean(axis=1) - grille[c][[2002,2003,2004]].mean(axis=1)
        for c in ["arbres","sol"]}).reset_index()
    variations["double"] = (variations.arbres < 0) & (variations.sol > 0)

    st.subheader("Moins d’arbres et une surface plus chaude au même endroit ?")
    carte, legende = st.columns([1.2,1])
    with carte:
        variations["classe"] = (variations.zone == "Brûlé").astype(int)
        variations["symbole"] = variations.double.map({True:"+",False:""})
        def matrice(champ):
            return variations.pivot(index="ligne", columns="colonne", values=champ).reindex(
                index=range(1,16), columns=range(1,16))

        variations["detail"] = [
            f"{r.zone} · pixel {r.pixel}<br>Couvert arboré · {fr(r.arbres,2)} points"
            f"<br>Surface · {fr(r.sol,2)} °C" for r in variations.itertuples()]
        fig = go.Figure(go.Heatmap(
            x=list(range(1,16)), y=list(range(1,16)), z=matrice("classe").values,
            text=matrice("symbole").fillna("").values, texttemplate="%{text}",
            textfont=dict(color="white",size=17),customdata=matrice("detail").fillna("").values,
            hovertemplate="%{customdata}<extra></extra>", hoverongaps=False,
            colorscale=[[0,BLEU],[1,ORANGE]], showscale=False, xgap=2, ygap=2))
        fig.update_xaxes(visible=False,constrain="domain")
        fig.update_yaxes(visible=False,autorange="reversed",scaleanchor="x",constrain="domain")
        fig.update_layout(height=355,margin=dict(t=5,b=5,l=5,r=5),plot_bgcolor="#e8ecef")
        st.plotly_chart(fig,use_container_width=True,config={"displayModeBar":False})
    with legende:
        st.write("Chaque case représente environ 1 km de côté. Le nord est en haut.")
        st.markdown("**Orange** · zone brûlée  \n**Bleu** · voisins  \n**Gris** · cases exclues")
        st.write("Le signe **+** indique les deux changements réunis, même si la variation est faible.")
        for zone,libelle in [("Brûlé","Pixels brûlés"),("Voisin","Pixels voisins")]:
            g = variations[variations.zone==zone]
            st.metric(libelle, f"{int(g.double.sum())} sur {len(g)}")
    st.caption("Survolez une case pour lire ses deux variations entre 2002–2004 et 2006–2008. "
               "Les pixels proches partagent une partie des mêmes conditions locales.")

    st.subheader("Que se passe-t-il au fil des années ?")
    choix = st.radio("Mesure à suivre", ["Couvert arboré","Température de surface"],horizontal=True)
    arbres = choix == "Couvert arboré"
    champ,unite = ("arbres","%") if arbres else ("sol","°C")
    # Les six années de référence viennent du bilan officiel. Seule la température
    # dispose d'un suivi complet du même groupe en 2005 et en 2009.
    annuel = serie.pivot(index="annee",columns="zone",values=champ)
    if not arbres:
        extra = brut[(brut.champ=="sol") & brut.annee.isin([2005,2009])]
        annuel = pd.concat([annuel,extra.pivot_table(index="annee",columns="zone",values="valeur")]).sort_index()
    fig = go.Figure()
    for zone,couleur in [("Brûlé",ORANGE),("Voisin",BLEU)]:
        fig.add_bar(x=annuel.index,y=annuel[zone],name=zone,marker_color=couleur,
                    text=[fr(v,1) for v in annuel[zone]],textposition="outside",cliponaxis=False,
                    hovertemplate="%{x} · %{y:.2f} "+unite+"<extra>"+zone+"</extra>")
    fig.add_vrect(x0=2004.55,x1=2005.45,fillcolor=ORANGE, opacity=.12,line_width=0)
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(title=choix+" ("+unite+")",range=[0,annuel.max().max()*1.18])
    fig.update_layout(height=350,margin=dict(t=12,l=5,b=5,r=5),legend=dict(orientation="h",y=1.04))
    st.plotly_chart(fig,use_container_width=True)
    if arbres:
        st.info("Dans la zone brûlée, les arbres couvrent en moyenne "
                f"{fr(avant.loc['Brûlé',champ],1)} % avant le feu, {fr(annuel.loc[2006,'Brûlé'],1)} % "
                f"en 2006 et {fr(annuel.loc[2008,'Brûlé'],1)} % en 2008. Le couvert remonte "
                "entre 2006 et 2008, sans retrouver son niveau moyen d’avant le feu.")
        st.caption("La bande indique l’année du feu. La mesure annuelle de 2005 mélange les périodes "
                   "autour de l’incendie. En 2009, six voisins manquent pour cette mesure.")
    else:
        difference = annuel["Brûlé"]-annuel["Voisin"]
        st.info(f"Après le feu de juillet 2005, l’écart de surface atteint {fr(difference[2005],2)} °C "
                f"en fin d’été. En 2008, il est de {fr(difference[2008],2)} °C, puis de "
                f"{fr(difference[2009],2)} °C en 2009. Il varie d’une année à l’autre.")
        st.caption("Les mesures de fin d’été 2005 et 2009 complètent le suivi. Elles restent hors "
                   "du calcul avant et après sur trois ans.")
    st.subheader("Comment lire les deux résultats du début ?")
    for c,nom,u in [("arbres","Couvert arboré","points"),("sol","Température de surface","°C")]:
        st.write(f"**{nom}** · La variation est de {fr(delta.loc['Brûlé',c],2)} {u} dans la zone brûlée "
                 f"et de {fr(delta.loc['Voisin',c],2)} {u} chez les voisins. "
                 f"La différence vaut **{fr(ecart[c],2)} {u}** avant arrondi des deux variations.")
    st.caption("MCD64A1 repère les surfaces brûlées. MOD44B estime le couvert arboré. MOD11A2 mesure "
               "la surface de jour sur six périodes de huit jours en fin d’été. L’altitude, le sol et "
               "l’humidité peuvent différer entre groupes. Un seul site ne permet pas de conclure que "
               "la perte d’arbres provoque des vagues de chaleur dans l’air.")
    st.download_button("Télécharger les variations par pixel",variations[
        ["pixel","zone","ligne","colonne","arbres","sol","double"]].rename(columns={
        "arbres":"variation_couvert_points","sol":"variation_surface_c","double":"perte_et_rechauffement"
        }).to_csv(index=False),"variations-modis.csv","text/csv")
