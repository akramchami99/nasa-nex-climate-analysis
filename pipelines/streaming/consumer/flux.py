"""Lecture Kafka, dédoublonnage par date d'acquisition et stockage HDFS."""
import argparse
import csv
from pathlib import Path

from pyspark.sql import SparkSession, functions as F

BASE = "hdfs://namenode:9000/nasa/firms/europe"


def enregistrer(lot, numero):
    # Un même numéro de micro-lot réécrit le même dossier en cas de reprise.
    lot.persist()
    try:
        if not lot.take(1):
            return
        lot.write.mode("overwrite").parquet(f"{BASE}/points/lot={numero}")
        points = lot.sparkSession.read.parquet(BASE+"/points").filter(
            "instant >= current_timestamp() - interval 24 hours AND instant <= current_timestamp()")
        resume = (points.groupBy(F.window("instant", "1 hour").alias("heure"))
                  .agg(F.count("*").alias("detections"), F.round(F.sum("frp"), 2).alias("frp_mw"),
                       F.max("instant").alias("derniere"))
                  .selectExpr("heure.start as utc", "detections", "frp_mw", "derniere")
                  .orderBy("utc"))
        resume.write.mode("overwrite").parquet(BASE+"/heures")
        fichier = Path("resultats/direct.csv")
        with fichier.with_suffix(".part").open("w", newline="") as sortie:
            writer = csv.writer(sortie)
            writer.writerow(resume.columns)
            writer.writerows(resume.collect())
        fichier.with_suffix(".part").replace(fichier)
        print("Lot", numero, "nouvelles détections", lot.count(), flush=True)
    finally:
        lot.unpersist()


def lancer(spark, une_fois):
    kafka = (spark.readStream.format("kafka")
             .option("kafka.bootstrap.servers", "kafka:9092")
             .option("subscribe", "firms-europe").option("startingOffsets", "earliest").load())
    schema = "acq_date string, acq_time string, satellite string, latitude string, longitude string, frp string, confidence string"
    points = (kafka.select(F.col("key").cast("string").alias("id"),
                           F.from_json(F.col("value").cast("string"), schema).alias("d"))
              .selectExpr("id", "d.satellite", "double(d.latitude) latitude", "double(d.longitude) longitude",
                          "double(d.frp) frp", "int(d.confidence) confiance",
                          "to_timestamp(concat(d.acq_date, lpad(d.acq_time,4,'0')), 'yyyy-MM-ddHHmm') instant")
              .filter("instant IS NOT NULL AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180 "
                      "AND frp >= 0 AND confiance BETWEEN 0 AND 100 AND id IS NOT NULL")
              .withWatermark("instant", "48 hours").dropDuplicatesWithinWatermark(["id"]))
    sortie = (points.writeStream.option("checkpointLocation", BASE+"/checkpoint")
              .foreachBatch(enregistrer))
    sortie = sortie.trigger(availableNow=True) if une_fois else sortie.trigger(processingTime="1 minute")
    sortie.start().awaitTermination()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--une-fois", action="store_true")
    args = parser.parse_args()
    spark = (SparkSession.builder.appName("FIRMS Europe")
             .config("spark.sql.session.timeZone", "UTC")
             .config("spark.sql.shuffle.partitions", "3").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    try:
        lancer(spark, args.une_fois)
    finally:
        spark.stop()
