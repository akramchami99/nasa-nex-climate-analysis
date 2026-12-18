"""Anomalies par mois du calendrier, déficit sur trois mois et cycles saisonniers."""
from pyspark.sql import SparkSession, Window, functions as F
from temperatures import exporter

BASE = "hdfs://namenode:9000/nasa/hydro"
C = F.col


def ecrire(table, nom, ordre):
    colonnes = [F.round(c, 4).alias(c) if t == "double" else C(c) for c, t in table.dtypes]
    exporter(table.select(*colonnes).orderBy(*ordre), BASE+"/indicateurs", nom, "2005-2014")


def diagnostics(df):
    temps = Window.partitionBy("code").orderBy("annee","mois").rowsBetween(-2, 0)
    saison = Window.partitionBy("code","mois")
    return (df.withColumn("pluie_3", F.when(F.count("*").over(temps)==3, F.sum("pluie").over(temps)))
            .withColumn("ref_3", F.avg("pluie_3").over(saison))
            .withColumn("deficit_3", C("ref_3") - C("pluie_3"))
            .withColumn("deficit_pct", F.when(C("ref_3") >= 10, 100*C("deficit_3")/C("ref_3")))
            .withColumn("anomalie_t", C("tmax") - F.avg("tmax").over(saison))
            .withColumn("anomalie_pr", C("pluie") - F.avg("pluie").over(saison))
            .withColumn("chaud_pct", 100*C("chaleur")/C("jours"))
            .withColumn("anomalie_35", C("chaud_pct")-F.avg("chaud_pct").over(saison)))


def rapport(spark):
    df = diagnostics(spark.read.parquet(BASE+"/mensuel")).cache()
    cles = ["code","pays"]
    ecrire(df.drop("sequence_seche"), "hydro", ["code","annee","mois"])
    annuel = (df.groupBy(*cles,"annee")
              .agg((F.sum(C("jours")*C("tmax"))/F.sum("jours")).alias("tmax"),
                   *[F.sum(c).alias(c) for c in ["jours","pluie","secs","fortes_pluies","chaleur",
                                                "extreme","chaud_sec","pluie_intense_mm"]],
                   F.max("sequence_seche").alias("sequence_seche"),
                   F.sum(F.when(C("deficit_pct")>=20,1).otherwise(0)).alias("fenetres_seches"),
                   F.count("deficit_pct").alias("fenetres_valides")))
    ecrire(annuel, "bilans", ["code","annee"])
    stats = (df.groupBy(*cles)
             .agg(F.corr("anomalie_t","deficit_3").alias("temperature_deficit"),
                  F.corr("anomalie_t","anomalie_pr").alias("temperature_pluie"),
                  F.count("deficit_3").alias("n")))
    ecrire(stats, "liens-climat", ["code"])

    # Les mois FIRMS sans ligne source restent absents.
    feux = spark.read.csv("hdfs://namenode:9000/nasa/firms/detections", header=True, inferSchema=True)
    # Test de sensibilité uniquement : le modèle ne reconstitue pas la météo
    # réellement observée le mois des incendies.
    calendrier = Window.partitionBy("code","mois")
    ecarts = (feux.join(df, ["code","annee","mois"])
              .withColumn("taux", C("detections")/C("jours"))
              .withColumn("ecart_feux", C("taux")-F.avg("taux").over(calendrier))
              .filter("deficit_3 is not null")
              .groupBy("code")
              .agg(F.count("*").alias("n_ecarts"),
                   F.corr("ecart_feux","anomalie_t").alias("r_anomalie_t"),
                   F.corr("ecart_feux","deficit_3").alias("r_deficit_3")))
    observations = (feux.join(df.select("code","annee","mois","jours"),["code","annee","mois"])
                    .groupBy("code","mois").agg((F.sum("detections")/F.sum("jours")).alias("feux_jour"),
                                                 F.count("*").alias("annees_firms")))
    cycle = (df.groupBy(*cles,"mois")
             .agg(F.avg("tmax").alias("tmax"), F.avg("pluie").alias("pluie"),
                  F.avg("secs").alias("secs"),F.avg("chaud_pct").alias("chaud_pct"),
                  F.avg("chaud_sec").alias("chaud_sec"),
                  (F.sum("pluie") / F.sum("jours")).alias("mm_jour"))
             .join(observations, ["code","mois"], "left"))
    # Référence annuelle propre au pays. Un mois sec de saison n'est pas
    # forcément un mois anormalement sec pour la période de l'année.
    annuel_mm = df.groupBy("code").agg((F.sum("pluie")/F.sum("jours")).alias("mm_ref"))
    cycle = (cycle.join(annuel_mm,"code").withColumn("ecart_sec", C("mm_ref")-C("mm_jour"))
             .cache())
    ecrire(cycle,"saisons-climat",["code","mois"])
    relations = (cycle.filter("feux_jour is not null").groupBy(*cles)
                 .agg(F.count("*").alias("n"),
                      *[F.corr(c,"feux_jour").alias("r_"+c) for c in
                        ["tmax","chaud_pct","ecart_sec","chaud_sec"]])
                 .join(ecarts, "code"))
    ecrire(relations, "liens-feux", ["code"])
    relations.show(truncate=False)


if __name__ == "__main__":
    spark = SparkSession.builder.appName("Bilans climatiques NEX").config("spark.sql.shuffle.partitions","6").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        rapport(spark)
    finally:
        spark.stop()
