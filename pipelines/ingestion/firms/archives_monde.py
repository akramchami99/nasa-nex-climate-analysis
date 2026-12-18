"""Archives des huit pays sélectionnés sur le relevé mondial de décembre 2026."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

import requests

PAYS = {"SSD": "South_Sudan", "BRA": "Brazil", "CAF": "Central_African_Republic",
        "AUS": "Australia", "GHA": "Ghana", "NGA": "Nigeria", "GIN": "Guinea", "TCD": "Chad"}
DOSSIER = Path("firms/historique")


def archive(couple):
    code, an = couple
    fichier = DOSSIER / f"{code}_{an}.csv"
    if fichier.exists():
        return
    url = f"https://firms.modaps.eosdis.nasa.gov/data/country/modis/{an}/modis_{an}_{PAYS[code]}.csv"
    for essai in range(4):
        try:
            r = requests.get(url, timeout=100)
            r.raise_for_status()
            if not r.content.startswith(b"latitude,longitude,brightness,") or not r.content.endswith(b"\n"):
                raise ValueError(url)
            fichier.with_suffix(".part").write_bytes(r.content)
            fichier.with_suffix(".part").replace(fichier)
            print(code, an, len(r.content), flush=True)
            return
        except (requests.RequestException, ValueError):
            if essai == 3:
                raise
            time.sleep(3 * (essai + 1))


if __name__ == "__main__":
    dossier = Path("firms/monde")
    dossier.mkdir(exist_ok=True, parents=True)
    for nom, url, prefixe in [
        ("monde.csv", "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Global_7d.csv", b"latitude,longitude"),
        ("pays.json", "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson", b"{"),
    ]:
        if not (dossier / nom).exists():
            r = requests.get(url, timeout=100)
            r.raise_for_status()
            if not r.content.startswith(prefixe):
                raise ValueError(url)
            (dossier / nom).write_bytes(r.content)
    DOSSIER.mkdir(exist_ok=True, parents=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(archive, [(c, a) for a in range(2005, 2015) for c in PAYS]))
