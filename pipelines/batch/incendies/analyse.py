"""Cycles saisonniers de chaleur et détections MODIS dans le centre de l'Espagne."""
import calendar
import hashlib
import tempfile
from pathlib import Path

import netCDF4 as nc
import numpy as np
import requests
from pyspark.sql import SparkSession, Window, functions as F
from temperatures import exporter, manifeste

BASE = "hdfs://namenode:9000/nasa/firms"


def chaleur(fichier):
    an, nom, taille, signature = fichier
    url = f"http://namenode:9870/webhdfs/v1/nasa/brut/{nom}?op=OPEN"
    with tempfile.TemporaryDirectory() as dossier:
        local = Path(dossier) / nom
        sha = hashlib.sha256()
        with requests.get(url, stream=True, timeout=120) as r, local.open("wb") as sortie:
            r.raise_for_status()
            for bloc in r.iter_content(1024**2):
                sha.update(bloc)
                sortie.write(bloc)
        if local.stat().st_size != taille or sha.hexdigest() != signature:
            raise ValueError(nom)
        with nc.Dataset(local) as ds:
            # 16 x 20 points de 0,25°, regroupés par blocs de 4 x 4.
            lat = ds["lat"][:].data.astype(float)
            lon = ds["lon"][:].data.astype(float) - 360
            y = np.flatnonzero((lat >= 38) & (lat < 42))
            x = np.flatnonzero((lon >= -6) & (lon < -1))
            if len(y) != 16 or len(x) != 20 or ds["tasmax"].units != "K":
                raise ValueError("Grille ou unité inattendue")
            poids = np.cos(np.radians(lat[y]))[None, :, None]
            debut = 0
            for mois in range(1, 13):
                jours = calendar.monthrange(an, mois)[1]
                fin = debut + jours
                t = ds["tasmax"][debut:fin, y[0]:y[-1]+1, x[0]:x[-1]+1].filled(np.nan)
                debut = fin
                if t.shape != (jours, 16, 20) or not np.isfinite(t).all():
                    raise ValueError(f"Grille incomplète en {an}-{mois}")
                def moyenne(v):
                    return (v * poids).reshape(jours, 4, 4, 5, 4).sum(axis=(0, 2, 4))
                total = moyenne(np.ones_like(t))
                temperature = moyenne(t) / total - 273.15
                chaud = 100 * moyenne(t >= np.float32(308.15)) / total
                for i, j in np.ndindex(4, 5):
                    yield an, mois, i+38, j-6, jours, float(temperature[i,j]), float(chaud[i,j])


def correlations(table, cible, comparaison):
    # Rang moyen des ex aequo pour Spearman, y compris les mois sans détection.
    for c in ["tmax_c", "chaud_pct", cible]:
        rang = F.rank().over(Window.orderBy(c))
        egalites = F.count("*").over(Window.partitionBy(c))
        table = table.withColumn("rang_"+c, rang + (egalites-1)/2)
    return table.agg(
        F.count("*").alias("n"),
        *[F.round(F.corr(prefix+c, prefix+cible), 4).alias(nom+"_"+c)
          for c in ["tmax_c", "chaud_pct"]
          for prefix, nom in [("", "pearson"), ("rang_", "spearman")]]
    ).withColumn("comparaison", F.lit(comparaison))


def sensibilite(feux, detail):
    # Même nombre de dates écartées dans chaque mois sur l'ensemble des dix ans.
    classement = Window.partitionBy("mois").orderBy(F.desc("points"), "jour")
    jours = (feux.groupBy("mois", "jour")
             .agg(F.count("*").alias("points"), F.sum("frp").alias("puissance"))
             .withColumn("rang", F.row_number().over(classement)))
    essais = feux.sparkSession.range(21).selectExpr("id as retrait")
    stats = (jours.crossJoin(essais).groupBy("mois", "retrait")
             .agg(F.sum("points").alias("total"), F.count("*").alias("jours_actifs"),
                  F.max("points").alias("pic"), F.min_by("jour", "rang").alias("date_pic"),
                  F.round(F.sum("puissance") / F.sum("points"), 2).alias("mw"),
                  F.sum(F.when(F.col("rang") > F.col("retrait"), F.col("points"))
                        .otherwise(0)).alias("reste")))
    poids = F.col("jours") * (F.sin(F.radians(F.col("lat")+1))-F.sin(F.radians("lat")))
    temperatures = (detail.groupBy("mois")
                    .agg(F.round(F.sum(poids * F.col("tmax_c")) / F.sum(poids), 2).alias("tmax"),
                         (F.sum("jours") / 20).cast("int").alias("jours")))
    return stats.join(temperatures, "mois").orderBy("retrait", "mois")


def calcul(spark):
    sha = {n:s for s,n in map(str.split, Path("empreintes.sha256").read_text().splitlines())}
    fichiers = [(a,n,t,sha[n]) for a,n,t in manifeste()]
    t = spark.createDataFrame(spark.sparkContext.parallelize(fichiers, 10).flatMap(chaleur),
        "annee int, mois int, lat int, lon int, jours int, tmax_c double, chaud_pct double").cache()
    if t.count() != 2400:
        raise ValueError("2400 lignes attendues")
    brut = spark.read.option("header", True).option("mode", "FAILFAST").csv(BASE+"/espagne/*.csv")
    points = (brut.selectExpr("to_date(acq_date) jour", "acq_time", "satellite",
              "cast(latitude as double) y", "cast(longitude as double) x",
              "cast(frp as double) frp", "cast(confidence as int) confiance", "type")
              .withColumn("annee", F.year("jour")).withColumn("mois", F.month("jour")))
    if points.select("annee","mois").distinct().count() != 120 or points.filter(
            "jour is null or annee < 2005 or annee > 2014").take(1):
        raise ValueError("Vérifier la couverture temporelle de FIRMS")
    feux = (points.filter("y >= 38 and y < 42 and x >= -6 and x < -1 and type = '0' "
                          "and confiance between 30 and 100 and frp >= 0")
            .dropDuplicates(["jour","acq_time","satellite","x","y"])
            .withColumn("lat", F.floor("y")).withColumn("lon", F.floor("x")))
    cles = ["annee","mois","lat","lon"]
    comptes = feux.groupBy(*cles).agg(F.count("*").alias("detections"), F.sum("frp").alias("frp"))
    detail = t.join(comptes, cles, "left").fillna(0, ["detections", "frp"]).cache()
    detail.write.mode("overwrite").parquet(BASE+"/mensuel")
    surface = 6371.0**2 * np.pi/180 * (F.sin(F.radians(F.col("lat")+1))-F.sin(F.radians("lat")))
    cycle = (detail.groupBy("mois","lat","lon")
             .agg(F.avg("tmax_c").alias("tmax_c"), F.avg("chaud_pct").alias("chaud_pct"),
                  F.sum("detections").alias("detections"), F.sum("jours").alias("jours"),
                  F.when(F.sum("detections") > 0, F.sum("frp")/F.sum("detections")).alias("frp_mw"))
             .withColumn("densite", F.col("detections")*30000/(surface*F.col("jours")))
             .orderBy("mois","lat","lon").cache())
    base = BASE + "/saisons"
    exporter(sensibilite(feux, detail), base, "comparaison", "2005-2014")
    exporter(cycle, base, "saisons", "2005-2014")
    centre = cycle.select(*[(F.col(c)-F.avg(c).over(Window.partitionBy("mois"))).alias(c)
                            for c in ["tmax_c", "chaud_pct", "densite"]])
    bilan = (correlations(cycle, "densite", "densite")
             .union(correlations(centre, "densite", "densite_centree"))
             .union(correlations(cycle.dropna(subset=["frp_mw"]), "frp_mw", "frp")))
    exporter(bilan, base, "correlations", "2005-2014")
    print("Lignes Espagne", brut.count(), "Détections retenues", feux.count())


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("NEX et MODIS")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        calcul(spark)
    finally:
        spark.stop()
