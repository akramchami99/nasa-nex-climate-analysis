"""Indicateurs mensuels calculés sur la même grille quotidienne pour pr et tasmax."""
import calendar
from datetime import date, timedelta
from pathlib import Path

import netCDF4 as nc
import numpy as np
from pyspark.sql import SparkSession
from commun import decoupage, ouvrir
from temperatures import manifeste

BASE = "hdfs://namenode:9000/nasa/hydro"
NEX = Path("/projet/pipelines/ingestion/nex")


def sources():
    def signatures(nom):
        return {f: s for s, f in map(str.split, (NEX / nom).read_text().splitlines())}

    t, p = signatures("empreintes.sha256"), signatures("pr.sha256")
    pluie = {}
    for ligne in (NEX / "pr.txt").read_text().splitlines():
        taille, url = ligne.split()
        nom = url.rsplit("/", 1)[1]
        an = int(nom.split("_")[-2])
        pluie[an] = (an, nom, int(taille), p[nom])
    fichiers = [((a, n, s, t[n]), pluie[a]) for a, n, s in manifeste()]
    if sorted(x[0][0] for x in fichiers) != list(range(2005, 2015)):
        raise ValueError("Il faut dix paires de fichiers")
    return fichiers


def verifier(ds, variable, unite, an):
    temps = ds["time"]
    dates = nc.num2date(temps[:], temps.units, temps.calendar)
    if ds[variable].units != unite or len(dates) != 365 + calendar.isleap(an):
        raise ValueError(f"{variable} {an} : unité ou durée inattendue")
    if not (np.allclose(ds["lat"][:], np.arange(-59.875,90,.25)) and
            np.allclose(ds["lon"][:], np.arange(.125,360,.25))):
        raise ValueError("Grille incorrecte")
    for i, d in enumerate(dates):
        if date(d.year,d.month,d.day) != date(an,1,1) + timedelta(days=i):
            raise ValueError("Date manquante ou dupliquée")


def lire(paire, grille):
    ids, noms = grille
    an = paire[0][0]
    with ouvrir(paire[0]) as temp, ouvrir(paire[1], "brut/pr") as precip:
        verifier(temp, "tasmax", "K", an)
        verifier(precip, "pr", "kg m-2 s-1", an)
        t, p = temp["tasmax"], precip["pr"]
        masque = (ids >= 0) & np.isfinite(t[0].filled(np.nan).ravel()) & np.isfinite(p[0].filled(np.nan).ravel())
        idx = np.flatnonzero(masque)
        pays = ids[idx]
        poids = np.cos(np.radians(temp["lat"][:].data.astype(float)))[idx // 1440]
        effectifs = np.bincount(pays, minlength=len(noms))
        retenus = np.flatnonzero(effectifs >= 20)
        surface = np.bincount(pays, weights=poids, minlength=len(noms))[retenus]

        def moyenne(v):
            return np.bincount(pays, weights=poids*v, minlength=len(noms))[retenus] / surface

        suite = np.zeros(len(idx), dtype=np.int16)
        maximum = suite.copy()
        jour = 0
        for mois in range(1, 13):
            n = calendar.monthrange(an, mois)[1]
            cumul = np.zeros((8, len(retenus)))
            for _ in range(n):
                kelvin = t[jour].filled(np.nan).ravel()
                flux = p[jour].filled(np.nan).ravel()
                if not np.array_equal(masque, (ids>=0) & np.isfinite(flux) & np.isfinite(kelvin)):
                    raise ValueError(f"Masque variable le jour {jour+1} de {an}")
                mm = flux[idx].astype(float) * 86400
                if mm.min() < 0:
                    raise ValueError(f"Précipitations négatives en {an}")
                v = kelvin[idx]
                sec, chaud = mm < 1, v >= np.float32(308.15)
                suite = (suite+1)*sec
                maximum = np.maximum(maximum, suite)
                for k, valeur in enumerate((v.astype(float)-273.15, mm, sec, mm>=20, chaud,
                                           v>=np.float32(313.15), sec & chaud, mm*(mm>=20))):
                    cumul[k] += moyenne(valeur)
                jour += 1
            cumul[0] /= n
            record = moyenne(maximum)
            for j, i in enumerate(retenus):
                yield (an, mois, *noms[i], int(effectifs[i]), n,
                       *[float(x) for x in cumul[:,j]], float(record[j]) if mois==12 else None)


def calcul(spark):
    grille = spark.sparkContext.broadcast(decoupage())
    rdd = spark.sparkContext.parallelize(sources(), 10).flatMap(lambda f: lire(f, grille.value))
    df = spark.createDataFrame(rdd, """annee int, mois int, code string, pays string, cellules int,
        jours int, tmax double, pluie double, secs double, fortes_pluies double, chaleur double,
        extreme double, chaud_sec double, pluie_intense_mm double, sequence_seche double""").cache()
    if df.groupBy("code").count().filter("count != 120").take(1):
        raise ValueError("Historique incomplet")
    if df.select("code","annee","mois").distinct().count() != df.count():
        raise ValueError("Doublon")
    df.write.mode("overwrite").parquet(BASE+"/mensuel")
    print(df.count(), "mois-pays traités")


if __name__ == "__main__":
    spark = SparkSession.builder.appName("NEX températures et précipitations").config("spark.sql.shuffle.partitions","6").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        calcul(spark)
    finally:
        spark.stop()
