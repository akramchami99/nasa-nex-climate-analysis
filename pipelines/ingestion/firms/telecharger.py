"""Téléchargement des fichiers MODIS et du connecteur Kafka pour Spark 3.5.1."""
import argparse
import hashlib
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()
session.mount("https://", HTTPAdapter(max_retries=Retry(
    total=4, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])))


def telecharger(url):
    r = session.get(url, timeout=90)
    r.raise_for_status()
    return r.content


def archives():
    dossier = Path("firms/espagne")
    dossier.mkdir(parents=True, exist_ok=True)
    for an in range(2005, 2015):
        nom = f"modis_{an}_Spain.csv"
        fichier = dossier / nom
        contenu = fichier.read_bytes() if fichier.exists() else telecharger(
            f"https://firms.modaps.eosdis.nasa.gov/data/country/modis/{an}/{nom}")
        if not contenu.startswith(b"latitude,longitude,brightness,") or b",frp," not in contenu.splitlines()[0]:
            raise ValueError(f"CSV inattendu pour {an}")
        if not fichier.exists():
            fichier.write_bytes(contenu)
        print(nom, len(contenu), "octets", flush=True)


def connecteur():
    dossier = Path("firms/jars")
    dossier.mkdir(parents=True, exist_ok=True)
    for groupe, nom, version in [
        ("org/apache/spark", "spark-sql-kafka-0-10_2.12", "3.5.1"),
        ("org/apache/spark", "spark-token-provider-kafka-0-10_2.12", "3.5.1"),
        ("org/apache/kafka", "kafka-clients", "3.4.1"),
        ("org/apache/commons", "commons-pool2", "2.11.1"),
    ]:
        jar = f"{nom}-{version}.jar"
        url = f"https://repo.maven.apache.org/maven2/{groupe}/{nom}/{version}/{jar}"
        contenu = telecharger(url)
        if hashlib.sha1(contenu).hexdigest() != telecharger(url+".sha1").decode().strip():
            raise ValueError("Téléchargement incomplet " + jar)
        (dossier / jar).write_bytes(contenu)
        print(jar)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kafka", action="store_true")
    if parser.parse_args().kafka:
        connecteur()
    else:
        archives()
