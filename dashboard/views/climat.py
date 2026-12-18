"""Lecture des indicateurs nationaux calculés par Spark."""
import plotly.graph_objects as go
import streamlit as st
from views.formatage import COURT, fr

BLEU = "#16728f"
ORANGE = "#ce5027"
VIOLET = "#6552a2"


def courbe(fig, axe, hauteur=325):
    fig.update_layout(height=hauteur, margin=dict(t=12, b=14, l=12, r=16), hovermode="x unified",
                      yaxis_title=axe, legend=dict(orientation="h", y=1.04, x=0))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def par_pays(lire, nom, pays):
    table = lire(nom)
    return table[table.pays == pays].copy()


def temperatures(lire, pays, mois):
    st.title("Températures · " + pays)
    st.write("Un pays plus chaud en moyenne connaît-il forcément plus de journées extrêmes ?")
    bilans = lire("bilans")
    annees = bilans[bilans.pays == pays]
    cycle = lire("saisons-climat")
    autres = sorted(set(bilans.pays) - {pays})
    choix = "Australie" if pays == "Brésil" else "Brésil"
    gauche, droite = st.columns(2)
    autre = gauche.selectbox("Comparer avec", autres, index=autres.index(choix))
    seuil = droite.radio("Maximum quotidien d’au moins", [35, 40],
                          format_func=lambda x: f"{x} °C", horizontal=True)
    champ = "chaleur" if seuil == 35 else "extreme"
    for col, nom in zip(st.columns(2), [pays, autre]):
        t = bilans[bilans.pays == nom]
        with col.container(border=True):
            st.markdown(f"**{nom}**")
            st.metric(f"Jours à {seuil} °C ou plus par an", fr(t[champ].mean(), 1))
            st.write(f"Moyenne des maximales · **{fr(t.tmax.mean(), 1)} °C**")
            st.caption(f"De {fr(t[champ].min(), 1)} à {fr(t[champ].max(), 1)} jours selon l’année")
    st.caption("On compte les jours dans chaque cellule de la grille, puis on fait la moyenne en tenant "
               "compte de sa surface. C’est pourquoi les résultats peuvent contenir des fractions de jour.")
    x = annees
    y = bilans[bilans.pays == autre]
    delta = x[champ].mean() - y[champ].mean()
    signe = (x.tmax.mean() - y.tmax.mean()) * delta
    conclusion = ("Le classement s’inverse entre la moyenne et les journées extrêmes." if signe < 0
                  else "Changez le seuil pour voir si le classement tient encore.")
    st.info(f"Écart entre les deux territoires · **{fr(abs(delta),1)} jours par an** à {seuil} °C ou plus. "
            + conclusion)
    st.subheader("Quand arrive la saison chaude ?")
    fig = go.Figure()
    for nom, couleur in [(pays,ORANGE), (autre,BLEU)]:
        serie = cycle[cycle.pays == nom].sort_values("mois")
        fig.add_scatter(x=COURT, y=serie.tmax, mode="lines+markers", name=nom,
                        line=dict(color=couleur, width=3), hovertemplate="%{y:.1f} °C")
    courbe(fig, "Moyenne des maximales (°C)")
    st.subheader(f"Le seuil de {seuil} °C sur dix ans")
    fig = go.Figure()
    for nom, groupe, couleur in [(pays,x,ORANGE),(autre,y,BLEU)]:
        fig.add_bar(x=groupe.annee, y=groupe[champ], name=nom, marker_color=couleur,
                    hovertemplate="%{y:.2f} jours")
    fig.update_xaxes(dtick=1)
    courbe(fig, "Jours par an")
    st.subheader("Quels mois sortent de l’ordinaire ?")
    t = par_pays(lire, "hydro", pays)
    mat = t.pivot(index="annee", columns="mois", values="anomalie_t")
    pic = t.loc[t.anomalie_t.idxmax()]
    st.write(f"En **{mois[int(pic.mois)-1].lower()} {int(pic.annee)}**, les maximales simulées dépassent de "
             f"**{fr(pic.anomalie_t,2)} °C** la moyenne des dix mois de {mois[int(pic.mois)-1].lower()}. "
             "On compare chaque mois à la même période de l’année.")
    borne = max(abs(mat.min().min()), abs(mat.max().max()))
    fig = go.Figure(go.Heatmap(z=mat.values, x=COURT, y=mat.index, colorscale="RdBu_r",
                    zmin=-borne, zmax=borne, colorbar=dict(title="°C", thickness=12), xgap=2, ygap=2,
                    hovertemplate="%{x} %{y} · %{z:+.2f} °C<extra></extra>"))
    fig.update_yaxes(dtick=1, autorange="reversed")
    courbe(fig, "", 390)
    st.caption("Le rouge indique un mois plus chaud que sa référence. Dix ans et un seul modèle "
               "ne suffisent pas à établir une tendance climatique de long terme.")


def precipitations(lire, pays, mois):
    st.title("Précipitations · " + pays)
    st.write("Le même cumul annuel peut venir de petites pluies régulières ou de quelques épisodes intenses.")
    an = par_pays(lire, "bilans", pays)
    t = par_pays(lire, "hydro", pays)
    cycle = par_pays(lire, "saisons-climat", pays)
    choix = st.selectbox("Année simulée", sorted(an.annee, reverse=True))
    a = an[an.annee == choix].iloc[0]
    m = t[t.annee == choix].sort_values("mois")
    part = 100*a.pluie_intense_mm/a.pluie if a.pluie else 0
    p, q, r = st.columns(3)
    p.metric("Cumul annuel", f"{fr(a.pluie)} mm", f"{a.pluie-an.pluie.mean():+.0f} mm sur la moyenne")
    q.metric("Jours avec au moins 1 mm", fr(a.jours-a.secs,1))
    r.metric("Jours avec au moins 20 mm", fr(a.fortes_pluies,1))
    st.info(f"Les jours à 20 mm ou plus apportent **{fr(part,1)} %** du cumul de {choix}. "
            "Les seuils sont appliqués à chaque cellule avant le calcul des moyennes nationales.")
    fig = go.Figure()
    fig.add_bar(x=COURT, y=m.pluie, name=str(choix), marker_color=BLEU, hovertemplate="%{y:.1f} mm")
    fig.add_scatter(x=COURT, y=cycle.pluie, name="Moyenne 2005 à 2014", mode="lines+markers",
                    line=dict(color=ORANGE, width=3), hovertemplate="%{y:.1f} mm")
    courbe(fig, "Cumul mensuel (mm)")
    st.subheader("Années sèches et humides")
    mini, maxi = an.loc[an.pluie.idxmin()], an.loc[an.pluie.idxmax()]
    st.write(f"Le cumul varie de **{fr(mini.pluie)} mm en {int(mini.annee)}** à "
             f"**{fr(maxi.pluie)} mm en {int(maxi.annee)}**.")
    fig = go.Figure()
    for titre, vals, couleur in [("Moins de 20 mm par jour",an.pluie-an.pluie_intense_mm,"#86c6d6"),
                                  ("Au moins 20 mm par jour",an.pluie_intense_mm,BLEU)]:
        fig.add_bar(x=an.annee,y=vals,name=titre,marker_color=couleur,hovertemplate="%{y:.1f} mm")
    fig.update_layout(barmode="stack")
    fig.update_xaxes(dtick=1)
    courbe(fig,"Cumul annuel (mm)")
    st.caption("La variable pr inclut aussi les précipitations solides en équivalent eau. "
               "Les millimètres indiquent une hauteur moyenne sur la surface renseignée du territoire.")


def secheresse(lire, pays, mois):
    st.title("Sécheresse · " + pays)
    st.write("Un été peu pluvieux peut être habituel. Pour repérer un manque d’eau inhabituel, "
             "je compare le cumul de trois mois avec la moyenne des mêmes trois mois sur toute la période.")
    t = par_pays(lire, "hydro", pays).dropna(subset=["pluie_3"])
    pic = t.loc[t.deficit_3.idxmax()]
    st.subheader("Combien de pluie a-t-il manqué ?")
    fin = int(pic.mois)
    debut = mois[(fin-3) % 12].lower()
    annee = int(pic.annee)
    periode = f"{debut} {annee-int(fin<3)} à {mois[fin-1].lower()} {annee}"
    st.write(f"Le plus grand déficit va de **{periode}**. Il manque **{fr(pic.deficit_3,1)} mm** "
             f"par rapport à la moyenne des mêmes trois mois.")
    fig = go.Figure(go.Bar(
        y=["Pluie simulée", "Moyenne habituelle"], x=[pic.pluie_3, pic.ref_3], orientation="h",
        marker_color=[ORANGE, BLEU], text=[fr(v,1)+" mm" for v in [pic.pluie_3, pic.ref_3]],
        textposition="outside", cliponaxis=False, hoverinfo="skip"))
    fig.update_xaxes(visible=False, range=[0, pic.ref_3*1.35])
    fig.update_layout(height=145, margin=dict(t=0,b=0,l=5,r=15))
    st.plotly_chart(fig,use_container_width=True)

    st.subheader("Les périodes sèches finissent-elles plus souvent sur un mois chaud ?")
    seuil = st.slider("Déficit minimum pour classer une période comme sèche (%)",10,60,20,step=5)
    valides = t.dropna(subset=["deficit_pct"])
    groupes = [valides[valides.deficit_pct >= seuil], valides[valides.deficit_pct < seuil]]
    st.write("Pour chaque période de trois mois, on regarde si la température maximale moyenne "
             "du dernier mois dépasse sa moyenne habituelle pour ce mois de l’année.")
    if all(len(g) for g in groupes):
        comptes = [int((g.anomalie_t > 0).sum()) for g in groupes]
        parts = [100*n/len(g) for n,g in zip(comptes,groupes)]
        fig = go.Figure(go.Bar(
            x=[f"Déficit ≥ {seuil} %", "Autres périodes"], y=parts,
            text=[f"{fr(p,1)} %<br>{n} sur {len(g)}" for p,n,g in zip(parts,comptes,groupes)],
            textposition="outside", marker_color=[ORANGE,BLEU], hoverinfo="skip", width=.52))
        fig.update_yaxes(range=[0,120], tickvals=[0,25,50,75,100], ticksuffix="%")
        fig.update_layout(height=300,margin=dict(t=10,b=10,l=5,r=5))
        st.plotly_chart(fig,use_container_width=True)
        diff = parts[0]-parts[1]
        sens = "plus" if diff > 0 else "moins"
        st.info(f"Au seuil de {seuil} %, la part des périodes qui finissent sur un mois plus chaud "
                f"est **{fr(abs(diff),1)} points {sens} élevée** dans le groupe sec."
                if abs(diff) >= .05 else "Les deux groupes ont la même proportion à 0,1 point près.")
        if min(map(len,groupes)) < 10:
            st.warning("Un groupe contient moins de dix périodes. Quelques mois peuvent changer le résultat.")
    else:
        st.info("Ce seuil ne permet pas de former deux groupes. Essayez un seuil plus bas ou changez de territoire.")
    st.caption(f"{len(valides)} périodes comparables. Les périodes se chevauchent. Les références sous "
               "10 mm sont écartées du calcul en pourcentage. Cette comparaison ne prouve pas un lien de cause à effet.")
    with st.expander("Voir le coefficient de corrélation sur toute la décennie"):
        ligne = par_pays(lire,"liens-climat",pays).iloc[0]
        st.write(f"Sur {int(ligne.n)} périodes, la corrélation de Pearson entre le déficit en mm et "
                 f"l’écart de température du dernier mois est de **{fr(ligne.temperature_deficit,2)}**. "
                 "Un signe positif indique que les déficits plus marqués vont plutôt avec des mois plus chauds. "
                 "Ce calcul utilise tous les cumuls disponibles et ne dépend pas du seuil.")
    st.subheader("Quand a-t-il plu moins que prévu ?")
    calendrier = t.pivot(index="annee",columns="mois",values="deficit_3").reindex(columns=range(1,13))
    limite = t.deficit_3.abs().max()
    fig = go.Figure(go.Heatmap(
        x=COURT, y=calendrier.index, z=calendrier.values, zmin=-limite,zmax=limite,
        colorscale=[[0,BLEU],[.5,"#f7f5ef"],[1,ORANGE]], xgap=2,ygap=2,
        texttemplate="%{z:.0f}",hoverongaps=False,showscale=False,
        hovertemplate="Fin en %{x} %{y}<br>Déficit sur trois mois · %{z:.1f} mm<extra></extra>"))
    fig.update_yaxes(autorange="reversed",dtick=1)
    fig.update_xaxes(side="top")
    fig.update_layout(height=350, margin=dict(t=15,l=5,b=5,r=5))
    st.caption("Orange et positif = pluie manquante en mm. Bleu et négatif = surplus. "
               "Chaque case termine une période de trois mois. Avril couvre donc février, mars et avril. "
               "Il manque le début de la série pour janvier et février 2005.")
    st.plotly_chart(fig,use_container_width=True)
    an = par_pays(lire,"bilans",pays)
    st.subheader("Combien de jours secs se suivent ?")
    st.write("Pour chaque cellule, on compte la plus longue série annuelle de jours sous 1 mm. "
             "On calcule ensuite la moyenne sur le territoire. Une série s’arrête au 31 décembre.")
    fig = go.Figure(go.Bar(x=an.annee,y=an.sequence_seche,marker_color=VIOLET,hovertemplate="%{y:.1f} jours<extra></extra>"))
    fig.update_xaxes(dtick=1)
    courbe(fig, "Durée moyenne (jours)", 265)
    st.caption("Ce diagnostic décrit un déficit de précipitations. Il ne mesure pas l’humidité du sol, "
               "les réserves d’eau ou les pertes agricoles.")
