"""FIRMS Europe, dernières 24 heures. Aucun rejeu des archives historiques."""
import argparse
import csv
import hashlib
import io
import json
import time
from datetime import datetime, timezone

import requests
from kafka import KafkaProducer

URL = "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Europe_24h.csv"


def publier(producer, precedents):
    r = requests.get(URL, timeout=60)
    r.raise_for_status()
    lecteur = csv.DictReader(io.StringIO(r.content.decode("utf-8-sig")))
    champs = ["acq_date", "acq_time", "satellite", "latitude", "longitude", "frp", "confidence"]
    if not set(champs).issubset(lecteur.fieldnames or []):
        raise ValueError("Format FIRMS inattendu")
    empreinte = hashlib.sha256(r.content).hexdigest()
    chemin = "http://namenode:9870/webhdfs/v1/nasa/firms/brut-europe/" + empreinte + ".csv"
    statut = requests.get(chemin+"?op=GETFILESTATUS", timeout=15)
    if statut.status_code == 404:
        cible = requests.put(chemin+"?op=CREATE&overwrite=true", allow_redirects=False, timeout=15)
        cible.raise_for_status()
        requests.put(cible.headers["Location"], data=r.content, timeout=60).raise_for_status()
    else:
        statut.raise_for_status()
    vus = set()
    envois = []
    for ligne in lecteur:
        identifiant = "|".join(ligne[c] for c in champs[:5])
        if identifiant not in precedents and identifiant not in vus:
            envois.append(producer.send("firms-europe", key=identifiant.encode(),
                                        value=json.dumps(ligne).encode()))
        vus.add(identifiant)
    for envoi in envois:
        envoi.get(timeout=30)
    print(datetime.now(timezone.utc), len(envois), "messages envoyés sur", len(vus), "détections")
    return vus


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--une-fois", action="store_true")
    args = parser.parse_args()
    client = KafkaProducer(bootstrap_servers="kafka:9092", acks="all")
    precedents = set()
    try:
        while True:
            try:
                precedents = publier(client, precedents)
            except requests.RequestException as erreur:
                if args.une_fois:
                    raise
                print(erreur)
            if args.une_fois:
                break
            time.sleep(900)
    finally:
        client.close()
