"""Contrôle des fichiers bruts et du Parquet journalier après temperatures.py."""
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from temperatures import exporter, lire_annee, manifeste


def audit(spark):
    periode = "2005-2014"
    base = "hdfs://namenode:9000/nasa/resultats/" + periode
    fichiers = manifeste()
    if sorted(an for an, _, _ in fichiers) != list(range(2005, 2015)):
        raise ValueError("Il faut un fichier par année de 2005 à 2014")
    lignes = Path("empreintes.sha256").read_text().splitlines()
    sha = {nom: valeur for valeur, nom in map(str.split, lignes)}
    controles = (spark.sparkContext.parallelize(fichiers, len(fichiers))
                 .flatMap(lambda f: lire_annee(f, sha[f[1]])).cache())
    schema = """jour string, zone string, total long, masquees long, non_finies long,
                retenues long, hors_plage long, min_c double, max_c double"""
    lignes = controles.filter(lambda x: x[0] == "controle").values()
    brut = spark.createDataFrame(lignes, schema).withColumn("jour", F.to_date("jour")).cache()
    jours = spark.read.parquet(base + "/jours")
    cles = ["jour", "zone"]
    for table in (brut, jours):
        if table.count() != 10956 or table.select(*cles).distinct().count() != 10956:
            raise ValueError("Un couple jour-zone manque ou apparaît plusieurs fois")
    ecarts = brut.join(jours, cles, "full").filter(
        "retenues IS NULL OR cellules IS NULL OR retenues != cellules")
    if ecarts.take(1):
        raise ValueError("Les effectifs ne correspondent pas au Parquet journalier")

    champs = ["total", "masquees", "non_finies", "retenues", "hors_plage"]
    bilan = (brut.groupBy(F.year("jour").alias("annee"), "zone")
             .agg(F.count("*").alias("jours"), *[F.sum(c).alias(c) for c in champs],
                  F.round(F.min("min_c"), 2).alias("min_c"),
                  F.round(F.max("max_c"), 2).alias("max_c"))
             .withColumn("exclues_pct", F.round(100 * (1 - F.col("retenues") / F.col("total")), 3))
             .orderBy("annee", "zone"))
    extremes = spark.createDataFrame(
        controles.filter(lambda x: x[0] == "extreme").values(),
        "jour string, latitude double, longitude double, tmax_c double"
    ).orderBy("jour", "latitude", "longitude")
    exporter(extremes, base, "extremes", periode)
    exporter(bilan, base, "qualite", periode)

    # Comparer les moyennes journalières d'une même zone et d'un même mois sur dix ans.
    serie = jours.withColumn("mois", F.month("jour"))
    groupes = ["zone", "mois"]
    stats = serie.groupBy(*groupes).agg(F.avg("tmax_c").alias("moyenne"),
                                         F.stddev_pop("tmax_c").alias("sigma"))
    alertes = (serie.join(stats, groupes).filter("sigma > 0")
               .withColumn("z", (F.col("tmax_c") - F.col("moyenne")) / F.col("sigma"))
               .filter("abs(z) > 3")
               .select("jour", "zone", *[F.round(c, 3).alias(c)
                                          for c in ["tmax_c", "moyenne", "sigma", "z"]])
               .orderBy("jour", "zone"))
    exporter(alertes, base, "alertes", periode)
    print("10 empreintes vérifiées, 10 956 effectifs conformes au Parquet")


if __name__ == "__main__":
    spark = (SparkSession.builder.appName("NASA qualité")
             .config("spark.sql.shuffle.partitions", "4").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    try:
        audit(spark)
    finally:
        spark.stop()
