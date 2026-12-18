"""Jours de chaleur et séries de trois jours dans les cellules NEX."""
import calendar
from pathlib import Path

import numpy as np
from pyspark.sql import SparkSession, functions as F
from temperatures import exporter, manifeste
from commun import decoupage, ouvrir

BASE = "hdfs://namenode:9000/nasa/chaleur"


def calcul_annee(fichier, grille):
    an = fichier[0]
    ids, noms = grille
    seuils = [30, 35, 40]
    with ouvrir(fichier) as ds:
        if ds["tasmax"].units != "K" or len(ds["time"]) != 365 + calendar.isleap(an):
            raise ValueError(an)
        lat = np.repeat(ds["lat"][:].data.astype(float), 1440)
        valides = (ids >= 0) & np.isfinite(ds["tasmax"][0].filled(np.nan).ravel())
        selection = np.flatnonzero(valides)
        zones = ids[selection]
        poids = np.cos(np.radians(lat[selection]))

        def total(v):
            return np.bincount(zones, weights=v*poids, minlength=len(noms))

        surface = total(1)
        effectifs = np.bincount(zones, minlength=len(noms))
        retenus = np.flatnonzero(effectifs >= 20)
        suites = np.zeros((3, len(selection)), dtype=np.int16)
        persistants = np.zeros((3, len(noms)))
        sommes = np.zeros((12, 4, len(noms)))
        jour = 0
        for m in range(12):
            for _ in range(calendar.monthrange(an, m+1)[1]):
                t = ds["tasmax"][jour].filled(np.nan).ravel()
                if not np.array_equal(valides, (ids >= 0) & np.isfinite(t)):
                    raise ValueError("Masque variable")
                v = t[selection]
                sommes[m, 0] += total(v.astype(float)-273.15)
                for k, seuil in enumerate(seuils):
                    chaud = v >= np.float32(seuil+273.15)
                    sommes[m, k+1] += total(chaud)
                    suites[k] = (suites[k] + 1) * chaud
                    # Le troisième jour valide aussi les deux précédents.
                    persistants[k] += total(3*(suites[k] == 3) + (suites[k] > 3))
                jour += 1
        for i in retenus:
            for k, seuil in enumerate(seuils):
                for m in range(12):
                    yield (an, *noms[i], int(effectifs[i]), seuil, m+1,
                           calendar.monthrange(an,m+1)[1], float(sommes[m,0,i]/surface[i]),
                           float(sommes[m,k+1,i]/surface[i]), float(persistants[k,i]/surface[i]))


def lancer(spark):
    sha = {n:s for s,n in map(str.split, Path("empreintes.sha256").read_text().splitlines())}
    fichiers = [(a,n,t,sha[n]) for a,n,t in manifeste()]
    grille = spark.sparkContext.broadcast(decoupage())
    lignes = spark.sparkContext.parallelize(fichiers,10).flatMap(lambda f: calcul_annee(f, grille.value))
    df = spark.createDataFrame(lignes, """annee int, code string, pays string, cellules int, seuil int,
                               mois int, jours int, somme double, chauds double, serie double""").cache()
    cles = ["code","pays","seuil"]
    annuels = (df.groupBy(*cles, "annee")
               .agg(F.first("cellules").alias("cellules"),
                    F.round(F.sum("somme")/F.sum("jours"),3).alias("tmax"),
                    F.round(F.sum("chauds"),3).alias("chauds"),
                    F.round(F.first("serie"),3).alias("persistants"))
               .orderBy("code","seuil","annee").cache())
    if annuels.filter("persistants > chauds or chauds > 366").take(1):
        raise ValueError("Vérifier le calcul des séries")
    exporter(annuels, BASE, "chaleur", "annuelle")
    for cle, nom in [(["mois"],"mensuelle"), ([], "decennie")]:
        table = (df.groupBy(*cles, *cle)
                 .agg(F.round(F.sum("somme")/F.sum("jours"),3).alias("tmax"),
                      F.round(F.sum("chauds")/10,3).alias("chauds"),
                      F.round(100*F.sum("chauds")/F.sum("jours"),3).alias("surface_pct"),
                      F.round(F.avg("serie"),3).alias("persistants"),
                      F.countDistinct("annee").alias("annees"))
                 .orderBy("code","seuil",*cle))
        if cle:
            table = table.drop("persistants")
        exporter(table, BASE, "chaleur", nom)
    print(annuels.select("code").distinct().count(), "territoires")


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("Chaleur persistante NEX")
             .config("spark.sql.shuffle.partitions","6").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        lancer(spark)
    finally:
        spark.stop()
