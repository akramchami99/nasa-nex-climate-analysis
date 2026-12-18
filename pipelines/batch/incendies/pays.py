"""Joindre les 80 archives MODIS aux cycles NEX des huit pays."""
import argparse
from pyspark.sql import SparkSession, functions as F
from temperatures import exporter

BASE = "hdfs://namenode:9000/nasa/firms"


def comparer(spark, mensuel):
    sources = (spark.read.option("header", True).option("mode", "FAILFAST")
               .csv(BASE+"/historique/*.csv")
               .withColumn("code", F.regexp_extract(F.input_file_name(), r"/([A-Z]{3})_[0-9]{4}.csv$", 1))
               .withColumn("annee", F.year("acq_date")).withColumn("mois", F.month("acq_date")))
    couverture = sources.select("code","annee","mois").distinct().cache()
    climat = spark.read.csv(BASE+"/climat", header=True, inferSchema=True)
    attendus = climat.select("code","mois").crossJoin(spark.range(2005,2015).selectExpr("id as annee"))
    if couverture.select("code","annee").distinct().count() != 80 or couverture.join(
            attendus, ["code","mois","annee"], "left_anti").take(1):
        raise ValueError("Vérifier les années et pays des archives MODIS")
    # Les fichiers nationaux recensent des événements. Un mois peut ne contenir aucune ligne.
    absents = attendus.join(couverture, ["code","mois","annee"], "left_anti")
    absents.orderBy("code","annee","mois").show()
    feux = (sources.filter("type = '0' and int(confidence) between 30 and 100 and double(frp) >= 0")
            .selectExpr("code","annee","mois","acq_date","acq_time","satellite","double(latitude) lat",
                        "double(longitude) lon","double(frp) puissance")
            .dropDuplicates(["code","acq_date","acq_time","satellite","lat","lon"]))
    if mensuel:
        cles = ["code", "annee", "mois"]
        comptes = feux.groupBy(*cles).agg(F.count("*").alias("detections"))
        detail = (couverture.join(comptes, cles, "left").fillna(0, ["detections"])
                  .orderBy(*cles).cache())
        exporter(detail, BASE, "detections", "mensuelles")
        return
    comptes = (feux.groupBy("code","mois")
               .agg(F.count("*").alias("detections"), F.round(F.avg("puissance"),2).alias("mw")))
    cycle = (climat.join(comptes, ["code","mois"], "left").fillna(0,["detections"])
             .withColumn("par_jour", F.round(F.col("detections")/F.col("jours"),3))
             .withColumn("densite", F.round(F.col("par_jour")*100000/F.col("km2"),4))
             .orderBy("code","mois").cache())
    exporter(cycle, BASE, "pays", "2005-2014")
    bilan = (cycle.groupBy("code","pays","km2")
             .agg(F.sum("detections").alias("total"),
                  F.max_by("mois","tmax").alias("mois_chaud"),
                  F.max_by("mois","par_jour").alias("mois_feux"),
                  F.round(F.corr("par_jour","tmax"),3).alias("pearson"),
                  F.round(F.corr("par_jour","chaud_pct"),3).alias("pearson_35"))
             .withColumn("par_100000",F.round(F.col("total")*100000/F.col("km2"),1))
             .orderBy(F.desc("total")))
    exporter(bilan, BASE, "classement", "2005-2014")
    bilan.show(truncate=False)


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("Saisons et feux dans huit pays")
             .config("spark.sql.shuffle.partitions","64").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("--mensuel", action="store_true")
        comparer(spark, parser.parse_args().mensuel)
    finally:
        spark.stop()
