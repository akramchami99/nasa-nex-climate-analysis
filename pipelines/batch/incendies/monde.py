"""Classement MODIS mondial et cycle thermique des huit pays de référence."""
import calendar
import sys
from commun import geometries, ouvrir
from pathlib import Path

import numpy as np
from pyspark.sql import SparkSession, functions as F
from temperatures import exporter, manifeste

BASE = "hdfs://namenode:9000/nasa/firms"
CODES = ["SSD", "BRA", "CAF", "AUS", "GHA", "NGA", "GIN", "TCD"]


def localiser(lignes):
    lignes = list(lignes)
    if not lignes:
        return
    sys.path.insert(0, "/projet/firms/geo")
    import shapely as sh
    x, y = np.array([(r.longitude, r.latitude) for r in lignes]).T
    codes = np.full(len(lignes), "---", dtype=object)
    for code, nom, poly in geometries():
        codes[sh.contains_xy(poly, x, y)] = code
    for code, r in zip(codes, lignes):
        yield code, r.acq_date, r.frp


def territoires():
    sys.path.insert(0, "/projet/firms/geo")
    import shapely as sh
    y, x = np.mgrid[-59.875:90:0.25, 0.125:360:0.25]
    x[x >= 180] -= 360
    surfaces = 6371**2 * np.radians(.25) * (
        np.sin(np.radians(y+.125)) - np.sin(np.radians(y-.125)))
    noms, cases = [], {}
    for code, nom, poly in geometries():
        if code in CODES:
            indices = np.flatnonzero(sh.contains_xy(poly, x, y))
            poids = surfaces.ravel()[indices]
            noms.append((code, nom, int(round(poids.sum()))))
            cases[code] = (indices, poids)
        else:
            noms.append((code, nom, None))
    if set(cases) != set(CODES):
        raise ValueError("Frontières incomplètes")
    return noms, cases


def saison(fichier, cases):
    with ouvrir(fichier) as ds:
        if ds["tasmax"].units != "K":
            raise ValueError("Unité inattendue")
        an = fichier[0]
        jour = 0
        for mois in range(1, 13):
            jours = calendar.monthrange(an, mois)[1]
            cumul = {c: np.zeros(2) for c in cases}
            for _ in range(jours):
                grille = ds["tasmax"][jour].filled(np.nan).ravel()
                jour += 1
                for c, (indices, p) in cases.items():
                    v = grille[indices]
                    poids = p * np.isfinite(v)
                    cumul[c] += (np.nansum(v * poids) / poids.sum() - 273.15,
                                 100 * poids[v >= np.float32(308.15)].sum() / poids.sum())
            for c, (t, part) in cumul.items():
                yield c, mois, jours, float(t), float(part)


def calcul(spark):
    noms, cases = territoires()
    pays = spark.createDataFrame(noms, "code string, pays string, km2 long").dropDuplicates(["code"])
    brut = spark.read.option("header", True).csv(BASE+"/brut-monde/monde.csv")
    dates = brut.agg(F.min("acq_date"), F.max("acq_date")).first()
    valides = (brut.filter("int(confidence) between 30 and 100 and double(frp) >= 0")
               .dropDuplicates(["latitude","longitude","acq_date","acq_time","satellite"])
               .selectExpr("double(longitude) longitude","double(latitude) latitude",
                           "acq_date","double(frp) frp"))
    geo = spark.createDataFrame(valides.coalesce(2).rdd.mapPartitions(localiser),
                                "code string, jour string, frp double").cache()
    monde = (geo.filter("code != '---'").groupBy("code")
             .agg(F.count("*").alias("detections"), F.round(F.avg("frp"),2).alias("mw"))
             .join(pays,"code").withColumn("debut",F.lit(dates[0])).withColumn("fin",F.lit(dates[1]))
             .orderBy(F.desc("detections"),"code"))
    exporter(monde, BASE, "monde", dates[1])
    print("Non attribuées", geo.filter("code = '---'").count(), flush=True)
    sha = {n:s for s,n in map(str.split, Path("empreintes.sha256").read_text().splitlines())}
    fichiers = [(a,n,t,sha[n]) for a,n,t in manifeste()]
    lignes = spark.sparkContext.parallelize(fichiers,10).flatMap(lambda f: saison(f, cases))
    temp = spark.createDataFrame(lignes, "code string, mois int, jours int, t double, part double")
    cycle = (temp.groupBy("code","mois")
             .agg(F.sum("jours").alias("jours"), F.round(F.sum("t")/F.sum("jours"),3).alias("tmax"),
                  F.round(F.sum("part")/F.sum("jours"),3).alias("chaud_pct"))
             .join(pays, "code").orderBy("code","mois").cache())
    exporter(cycle, BASE, "climat", "2005-2014")


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("MODIS monde et climat NEX")
             .config("spark.sql.shuffle.partitions","4").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        calcul(spark)
    finally:
        spark.stop()
