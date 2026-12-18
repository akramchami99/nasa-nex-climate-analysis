"""Moyennes journalières et mensuelles par bande de latitude."""
import argparse
import calendar
import csv
import hashlib
import tempfile
from datetime import date, timedelta
from pathlib import Path

import netCDF4 as nc
import numpy as np
import requests
from pyspark.sql import SparkSession, functions as F


def carte_mensuelle(total, effectif, poids):
    # Regrouper 10 x 10 cellules de 0,25° et centrer la carte sur Greenwich.
    def regrouper(tableau):
        bloc = (tableau * poids[:, None]).reshape(60, 10, 144, 10)
        return np.roll(bloc.sum(axis=(1, 3)), 72, axis=1)

    n = regrouper(effectif)
    kelvin = np.divide(regrouper(total), n, out=np.full_like(n, np.nan), where=n > 0)
    return (kelvin - 273.15).astype("float32")


def lire_annee(fichier, empreinte=None):
    an, nom, taille = fichier
    audit = empreinte is not None
    if audit:
        sha = hashlib.sha256()
    # NetCDF a besoin d'un fichier accessible en lecture aléatoire sur le worker.
    url = "http://namenode:9870/webhdfs/v1/nasa/brut/" + nom
    with tempfile.TemporaryDirectory() as dossier:
        local = Path(dossier) / nom
        with requests.get(url, params={"op":"OPEN"}, stream=True, timeout=120) as r:
            r.raise_for_status()
            with local.open("wb") as sortie:
                for bloc in r.iter_content(1024**2):
                    if audit:
                        sha.update(bloc)
                    sortie.write(bloc)
        if audit and sha.hexdigest() != empreinte:
            raise ValueError("Empreinte SHA-256 incorrecte pour " + nom)
        if local.stat().st_size != taille:
            raise ValueError("Taille incorrecte pour " + nom)
        with nc.Dataset(local) as ds:
            t, temps = ds["tasmax"], ds["time"]
            dates = nc.num2date(temps[:], temps.units, temps.calendar)
            if t.units != "K" or len(dates) != 365 + calendar.isleap(an):
                raise ValueError("Unité ou calendrier inattendu")
            lat = ds["lat"][:].data.astype(float)
            if not (np.allclose(lat, np.arange(-59.875, 90, .25)) and
                    np.allclose(ds["lon"][:], np.arange(.125, 360, .25))):
                raise ValueError("Grille géographique inattendue")
            poids = np.cos(np.radians(lat))
            # Les parallèles sont plus courts près des pôles.
            zones = {"Sud": lat < -23.5, "Tropiques": abs(lat) <= 23.5, "Nord": lat > 23.5}
            for i, jour in enumerate(dates):
                if jour.strftime("%Y-%m-%d") != (date(an, 1, 1) + timedelta(days=i)).isoformat():
                    raise ValueError(f"Date inattendue dans {nom} au jour {i+1}")
                brut = t[i]
                grille = brut.filled(np.nan)
                valide = np.isfinite(grille)
                if audit:
                    manquant = np.ma.getmaskarray(brut)
                    suspect = valide & ((grille < 183.15) | (grille > 333.15))
                    for y, x in zip(*np.where(suspect)):
                        lon = (float(ds["lon"][x]) + 180) % 360 - 180
                        yield ("extreme", (jour.strftime("%Y-%m-%d"), float(lat[y]), lon,
                                           round(float(grille[y, x]) - 273.15, 3)))
                    for zone, masque in zones.items():
                        v = grille[masque][valide[masque]]
                        n = int(masque.sum()) * grille.shape[1]
                        absents = int(manquant[masque].sum())
                        if not v.size:
                            raise ValueError(f"Zone vide le {jour} ({zone})")
                        suspects = int(suspect[masque].sum())
                        yield ("controle", (jour.strftime("%Y-%m-%d"), zone, n, absents,
                                            n - absents - v.size, v.size, suspects,
                                            float(v.min()) - 273.15, float(v.max()) - 273.15))
                    continue
                nb = valide.sum(axis=1)
                valeurs = np.where(valide, grille, 0)
                somme = valeurs.sum(axis=1, dtype=float)
                if jour.day == 1:
                    total = np.zeros_like(grille, dtype=float)
                    effectif = np.zeros_like(grille, dtype=int)
                total += valeurs
                effectif += valide
                if jour.day == calendar.monthrange(an, jour.month)[1]:
                    carte = carte_mensuelle(total, effectif, poids)
                    yield ("carte", (jour.strftime("%Y-%m"), carte.tobytes()))
                chaud = ((grille >= np.float32(308.15)) & valide).sum(axis=1)
                for zone, masque in zones.items():
                    w = poids * masque
                    surface = float(w @ nb)
                    if surface == 0:
                        raise ValueError("Aucune donnée pour " + zone)
                    moyenne = float(w @ somme) / surface - 273.15
                    part = 100 * float(w @ chaud) / surface
                    yield ("jour", (jour.strftime("%Y-%m-%d"), zone, moyenne, part, int(nb[masque].sum())))


def exporter(table, base, nom, periode):
    table.coalesce(1).write.mode("overwrite").option("header", True).csv(base+"/"+nom)
    with open(f"resultats/{nom}-{periode}.csv", "w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(table.columns)
        writer.writerows(table.collect())


def bilan(jours):
    # Les records portent sur la moyenne de la zone. En cas d'égalité, garder le premier jour.
    premier = F.min(F.struct("tmax_c", "jour"))
    dernier = F.min(F.struct((-F.col("tmax_c")).alias("inverse"), "jour"))
    return (jours.groupBy(F.year("jour").alias("annee"), "zone")
            .agg(F.count("*").alias("jours"),
                 F.round(F.avg("tmax_c"), 2).alias("tmax_moyenne_c"),
                 F.round(F.avg("surface_35_pct"), 3).alias("surface_35_pct"),
                 F.round(premier["tmax_c"], 2).alias("min_c"),
                 premier["jour"].alias("date_min"),
                 F.round(-dernier["inverse"], 2).alias("max_c"),
                 dernier["jour"].alias("date_max"),
                 F.sum((F.col("surface_35_pct") >= 10).cast("int")).alias("jours_10_pct"))
            .orderBy("annee", "zone"))


def manifeste(annee=None):
    fichiers = []
    for ligne in Path("files.txt").read_text().splitlines():
        taille, url = ligne.split()
        nom = url.split("/")[-1]
        an = int(nom.split("_")[-2])
        if annee is None or an == annee:
            fichiers.append((an, nom, int(taille)))
    if not fichiers:
        raise ValueError("Année absente du manifeste")
    return fichiers


def calcul(spark, annee):
    fichiers = manifeste(annee)
    donnees = spark.sparkContext.parallelize(fichiers, len(fichiers)).flatMap(lire_annee).cache()
    rdd = donnees.filter(lambda x: x[0] == "jour").values()
    schema = "jour string, zone string, tmax_c double, surface_35_pct double, cellules long"
    jours = spark.createDataFrame(rdd, schema).withColumn("jour", F.to_date("jour")).cache()
    attendu = 3 * sum(365 + calendar.isleap(a) for a, _, _ in fichiers)
    if jours.select("jour","zone").distinct().count() != attendu or jours.count() != attendu:
        raise ValueError("Dates manquantes ou dupliquées")
    mois = (jours.groupBy(F.date_format("jour","yyyy-MM").alias("mois"), "zone")
            .agg(F.count("*").alias("jours"),
                 F.round(F.avg("tmax_c"), 2).alias("tmax_moyenne_c"),
                 F.round(F.avg("surface_35_pct"), 3).alias("surface_35_pct"))
            .orderBy("mois","zone"))
    periode = str(annee or "2005-2014")
    base = "hdfs://namenode:9000/nasa/resultats/" + periode
    cartes = donnees.filter(lambda x: x[0] == "carte").values()
    spark.createDataFrame(cartes, "mois string, grille_f32 binary").write.mode("overwrite").parquet(base+"/cartes")
    grilles = {m: np.frombuffer(buf, dtype="float32").reshape(60,144) for m,buf in cartes.collect()}
    if len(grilles) != 12 * len(fichiers):
        raise ValueError("Cartes manquantes")
    np.savez_compressed(f"resultats/cartes-{periode}.npz", **grilles)
    jours.write.mode("overwrite").parquet(base+"/jours")
    exporter(mois, base, "mois", periode)
    exporter(bilan(jours), base, "annees", periode)
    mois.show(6)
    print(periode, attendu, "couples jour-zone")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--annee", type=int)
    args = parser.parse_args()
    spark = (SparkSession.builder.appName("NASA températures")
             .config("spark.sql.shuffle.partitions","4").getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    try:
        calcul(spark, args.annee)
    finally:
        spark.stop()
