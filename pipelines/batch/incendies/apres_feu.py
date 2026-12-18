"""Comparaison locale avant et après le feu de juillet 2005, à grille constante."""
import json
import numpy as np
from pyspark.sql import SparkSession, functions as F
from temperatures import exporter

BASE = "hdfs://namenode:9000/nasa/firms"


def regrouper(d, ref):
    # Le coin inférieur gauche varie entre produits. Utiliser les centres MODIS
    # dans leur projection sinusoïdale commune, et non les indices bruts.
    i, j = np.indices((d["nrows"], d["ncols"]))
    x = float(d["xllcorner"]) + (j + .5) * float(d["cellsize"])
    y = float(d["yllcorner"]) + (d["nrows"] - i - .5) * float(d["cellsize"])
    col = np.floor((x - float(ref["xllcorner"])) / float(ref["cellsize"])).astype(int)
    bas = np.floor((y - float(ref["yllcorner"])) / float(ref["cellsize"])).astype(int)
    return ((ref["nrows"] - 1 - bas) * ref["ncols"] + col).ravel()


def mesures(doc, ref):
    pixel = regrouper(doc, ref)
    bandes = {(v["modis_date"], v["band"]): np.array(v["data"]) for v in doc["subset"]}
    for date in sorted({d for d, _ in bandes}):
        an = int(date[1:5])
        if (date, "Burn_Date") in bandes:
            v = bandes[date, "Burn_Date"]
            ok = (bandes[date, "QA"] == 3) & ((v == 0) | ((v >= 196) & (v <= 212)))
            champ, valeurs = "brule", (v > 0).astype(float)
        elif (date, "Percent_Tree_Cover") in bandes:
            valeurs = bandes[date, "Percent_Tree_Cover"]
            qualite = bandes[date, "Quality"]
            ok = (valeurs >= 0) & (valeurs <= 100) & (qualite == 0)
            champ = "arbres"
        else:
            v = bandes[date, "LST_Day_1km"]
            ok = (v >= 7500) & ((bandes[date, "QC_Day"] & 3) == 0)
            champ, valeurs = "sol", v * .02 - 273.15
        for p, valeur in zip(pixel[ok], valeurs[ok]):
            yield int(p), an, champ, float(valeur)


def calcul(spark):
    docs = spark.sparkContext.wholeTextFiles(BASE+"/site/*.json").values().map(json.loads).cache()
    if docs.count() != 10:
        raise ValueError("Dix fichiers MODIS attendus")
    ref = docs.filter(lambda d: any(v["band"] == "LST_Day_1km" for v in d["subset"])).first()
    donnees = spark.createDataFrame(docs.flatMap(lambda d: mesures(d, ref)),
                                     "pixel int, annee int, champ string, valeur double")
    moy = (donnees.groupBy("pixel","annee","champ")
           .agg(F.avg("valeur").alias("valeur"), F.count("*").alias("n")).cache())
    groupes = (moy.filter("champ='brule' and n=4 and valeur in (0,1)")
               .select("pixel", F.when(F.col("valeur")==1, "Brûlé").otherwise("Voisin").alias("zone")))
    suivi = (moy.filter("(champ='sol' and n>=4) or (champ='arbres' and n>=10)")
             .join(groupes, "pixel").cache())
    panel = suivi.filter("annee in (2002,2003,2004,2006,2007,2008)")
    fixes = panel.groupBy("pixel").count().filter("count=12")
    bilan = (panel.join(fixes,"pixel").groupBy("zone","annee").pivot("champ",["arbres","sol"])
             .avg("valeur").join(panel.join(fixes,"pixel").groupBy("zone")
                                  .agg(F.countDistinct("pixel").alias("pixels")), "zone")
             .orderBy("zone","annee").cache())
    bilan.show()
    if bilan.count() != 12:
        raise ValueError("Échantillon incomplet")
    # Conserver aussi les mesures disponibles autour de la comparaison principale.
    pixels = (suivi.join(fixes.select("pixel"), "pixel")
              .withColumn("ligne", F.floor(F.col("pixel") / ref["ncols"]) + 1)
              .withColumn("colonne", F.col("pixel") % ref["ncols"] + 1)
              .orderBy("pixel", "annee", "champ"))
    exporter(pixels, BASE, "modis", "pixels")
    exporter(bilan, BASE, "modis", "annuel")
    resume = (bilan.withColumn("periode", F.when(F.col("annee")<2005,"avant").otherwise("apres"))
              .groupBy("zone","periode","pixels").agg(F.avg("arbres").alias("arbres"),F.avg("sol").alias("sol"))
              .orderBy("zone","periode"))
    exporter(resume, BASE, "modis", "comparaison")


if __name__ == "__main__":
    spark = SparkSession.builder.appName("MODIS après feu").config("spark.sql.shuffle.partitions","4").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        calcul(spark)
    finally:
        spark.stop()
