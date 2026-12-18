"""Trace les deux indicateurs calculés par Spark, sans retraiter les grilles."""
import csv
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

periode = sys.argv[1] if len(sys.argv)>1 else "2005-2014"
racine = Path(__file__).resolve().parents[1] / "resultats"
with (racine/f"mois-{periode}.csv").open() as fichier:
    lignes = list(csv.DictReader(fichier))

fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
fig.subplots_adjust(left=.085, right=.965, top=.77, bottom=.14, hspace=.36)
fig.text(.085,.935,"Les fortes chaleurs selon la latitude",size=21,weight="bold",color="#142d40")
fig.text(.085,.885,f"Simulation historique ACCESS-CM2   /   {periode}   /   Cellules terrestres renseignées",size=11,color="#445b69")
zones = [("Nord","Au nord de 23,5° N","#175d97"), ("Tropiques","Entre 23,5° S et 23,5° N","#c34c18"),
         ("Sud","Au sud de 23,5° S","#087969")]
for ax, cle, titre in zip(axes, ["tmax_moyenne_c","surface_35_pct"],
        ["Moyenne des températures maximales quotidiennes (°C)",
         "Part moyenne de la surface atteignant au moins 35 °C chaque jour"]):
    for zone, label, couleur in zones:
        serie = [r for r in lignes if r["zone"]==zone]
        ax.plot([float(r[cle]) for r in serie], label=label, color=couleur, lw=2)
    ax.set_title(titre,loc="left",fontsize=12,pad=10,color="#142d40")
    ax.grid(axis="y",color="#dce4e8")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,pad=7,colors="#445b69")
    ax.set_xlim(0,len(serie)-1)
axes[1].yaxis.set_major_formatter(PercentFormatter(100,decimals=0))
axes[1].set_ylim(bottom=0)
if len(serie)==12:
    axes[1].set_xticks(range(12),"Jan Fév Mar Avr Mai Juin Juil Août Sep Oct Nov Déc".split())
else:
    axes[1].set_xticks(range(0,len(serie),12),[r["mois"][:4] for r in serie[::12]])
fig.legend(*axes[0].get_legend_handles_labels(),loc="upper left",bbox_to_anchor=(.075,.875),ncol=3,frameon=False)
fig.text(.085,.035,"NASA NEX-GDDP-CMIP6 v2.0   /   Moyennes mensuelles pondérées par la surface des cellules valides",color="#445b69",size=9)
fig.savefig(racine/f"temperatures-{periode}.png",dpi=135)
