"""Petite fenêtre autour de la concentration de détections du 21 juillet 2005."""
from pathlib import Path
import requests

dossier = Path("firms/site")
dossier.mkdir(exist_ok=True, parents=True)
for produit, debut, fin in [
    ("MCD64A1", "A2005182", "A2005182"),
    ("MOD44B", "A2002001", "A2010001"),
    *(("MOD11A2", f"A{an}225", f"A{an}265") for an in range(2002,2010)),
]:
    chemin = dossier / f"{produit}_{debut}.json"
    if chemin.exists():
        continue
    r = requests.get(f"https://modis.ornl.gov/rst/api/v1/{produit}/subset", timeout=90,
                     params=dict(latitude=39.6, longitude=-5.4, startDate=debut, endDate=fin,
                                 kmAboveBelow=7, kmLeftRight=7))
    r.raise_for_status()
    if not r.json()["subset"]:
        raise ValueError(chemin)
    chemin.write_bytes(r.content)
    print(chemin, flush=True)
