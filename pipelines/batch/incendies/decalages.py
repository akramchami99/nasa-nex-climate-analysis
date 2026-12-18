"""Comparer les saisons puis les écarts au cycle habituel, avec 0 à 3 mois de décalage."""
import numpy as np
from pyspark.sql import SparkSession
from temperatures import exporter

BASE = "hdfs://namenode:9000/nasa"


def ecarts(x):
    # Une colonne par mois du calendrier, une ligne par année.
    return (x - np.nanmean(x, axis=0)).ravel()


def analyser(groupe):
    code, lignes = groupe
    lignes = sorted(lignes, key=lambda x: (x.annee, x.mois))
    dates = [(a, m) for a in range(2005, 2015) for m in range(1, 13)]
    if [(x.annee, x.mois) for x in lignes] != dates:
        raise ValueError(f"Calendrier incomplet pour {code}")

    def champ(nom):
        return np.array([x[nom] for x in lignes], dtype=float).reshape(10, 12)

    jours = champ("jours")
    feux = champ("detections")
    taux = ecarts(feux / jours)
    pluie = champ("pluie")
    temp = champ("tmax")
    # Les 12 fenêtres possibles incluent celles qui traversent décembre.
    trimestres = (np.arange(12)[:, None] + np.arange(3)) % 12
    sec = pluie.mean(axis=0)[trimestres].sum(axis=1).argmin()
    chaud = temp.mean(axis=0)[trimestres].mean(axis=1).argmax()
    complet = np.isfinite(feux).all(axis=1)
    disponibles = np.isfinite(feux)

    def saison(debut):
        masque = np.zeros(12, dtype=bool)
        masque[trimestres[debut]] = True

        def moyenne(selection):
            return feux[selection].sum() / jours[selection].sum()

        def annuel(m):
            return feux[:, m].sum(axis=1) / jours[:, m].sum(axis=1)

        part = 100 * np.nansum(feux[:, masque]) / np.nansum(feux)
        rapport = moyenne(disponibles & masque) / moyenne(disponibles & ~masque)
        nb = np.sum(complet & (annuel(masque) > annuel(~masque)))
        return int(debut + 1), round(float(part), 3), round(float(rapport), 3), int(nb)

    bilan = (code, lignes[0].pays, int(complet.sum()), *saison(sec), *saison(chaud))
    series = [ecarts(temp), -ecarts(pluie), champ("deficit_3").ravel(),
              ecarts(champ("chaud_sec") / jours)]
    # Décaler avant d'écarter les mois manquants pour respecter le calendrier.
    # Juin 2005 est le premier mois avec 3 mois de cumul et 3 mois de recul.
    indices = np.flatnonzero(np.isfinite(taux) & (np.arange(120) >= 5))
    liens = []
    for retard in range(4):
        def correlation(x):
            valeurs = x[indices - retard]
            if not np.isfinite(valeurs).all():
                raise ValueError(f"Indicateur manquant pour {code}")
            return round(float(np.corrcoef(valeurs, taux[indices])[0, 1]), 4)
        liens.append((code, retard, len(indices), *map(correlation, series)))
    return bilan, liens


def calcul(spark):
    def lire(chemin):
        return spark.read.csv(BASE + chemin, header=True, inferSchema=True)

    feux = lire("/firms/detections")
    climat = lire("/hydro/indicateurs/hydro")
    table = (climat.join(feux.select("code").distinct(), "code")
             .join(feux, ["code", "annee", "mois"], "left"))
    # Seules les séries mensuelles agrégées sont regroupées par pays.
    groupes = table.rdd.groupBy(lambda x: x.code, 8).map(analyser).collect()
    if len(groupes) != 8:
        raise ValueError("Huit pays attendus")
    bilans = spark.createDataFrame([b for b, _ in groupes],
        "code pays annees debut_sec part_sec ratio_sec ans_sec debut_chaud part_chaud ratio_chaud ans_chaud".split())
    liens = spark.createDataFrame([ligne for _, bloc in groupes for ligne in bloc],
        "code decalage n temperature manque_pluie deficit_3 chaud_sec".split())
    exporter(bilans.orderBy("code"), BASE+"/hydro/indicateurs", "periodes-feux", "2005-2014")
    exporter(liens.orderBy("code", "decalage"), BASE+"/hydro/indicateurs", "decalages", "2005-2014")


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("Calendrier des feux et du climat")
             .config("spark.sql.shuffle.partitions", "8").getOrCreate())
    try:
        spark.sparkContext.setLogLevel("ERROR")
        calcul(spark)
    finally:
        spark.stop()
