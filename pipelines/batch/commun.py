import hashlib
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import netCDF4 as nc
import numpy as np
import requests


def geometries():
    sys.path.insert(0, "/projet/firms/geo")
    import shapely as sh
    url = "http://namenode:9870/webhdfs/v1/nasa/firms/brut-monde/pays.json?op=OPEN"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    for obj in r.json()["features"]:
        p = obj["properties"]
        code = p["ISO_A3"] if p["ISO_A3"] != "-99" else p["ADM0_A3"]
        polygone = sh.geometry.shape(obj["geometry"])
        sh.prepare(polygone)
        yield code, p["NAME_FR"], polygone


def decoupage():
    sys.path.insert(0, "/projet/firms/geo")
    import shapely as sh
    y, x = np.mgrid[-59.875:90:0.25, 0.125:360:0.25]
    x[x >= 180] -= 360
    ids = np.full(y.shape, -1, dtype=np.int32)
    noms = []
    for code, pays, forme in geometries():
        ouest, sud, est, nord = forme.bounds
        boite = (x >= ouest) & (x <= est) & (y >= sud) & (y <= nord)
        ids[boite] = np.where(sh.contains_xy(forme, x[boite], y[boite]), len(noms), ids[boite])
        noms.append((code, pays))
    return ids.ravel(), noms


@contextmanager
def ouvrir(fichier, dossier="brut"):
    an, nom, taille, signature = fichier
    url = f"http://namenode:9870/webhdfs/v1/nasa/{dossier}/{nom}?op=OPEN"
    with tempfile.TemporaryDirectory() as dossier:
        local = Path(dossier) / nom
        sha = hashlib.sha256()
        with local.open("wb") as sortie:
            while sortie.tell() < taille:
                n = min(16 * 1024**2, taille - sortie.tell())
                for essai in range(4):
                    try:
                        r = requests.get(url, params={"offset": sortie.tell(), "length": n}, timeout=90)
                        r.raise_for_status()
                        bloc = r.content
                        if len(bloc) != n:
                            raise IOError("Bloc HDFS incomplet")
                        break
                    except IOError:
                        if essai == 3:
                            raise
                sha.update(bloc)
                sortie.write(bloc)
        if local.stat().st_size != taille or sha.hexdigest() != signature:
            raise ValueError(nom)
        with nc.Dataset(local) as ds:
            yield ds
