"""Construit routeassist/lexique.json : noms français des localités de Tunisie dans OSM.

Usage (après osrm\\preparer.ps1) : pip install osmium puis python osrm/extraire_lexique.py
"""
import json
import re
from pathlib import Path

import osmium

ICI = Path(__file__).resolve().parent
RANGS = {"city": 0, "town": 1, "suburb": 2, "village": 3, "island": 2}


def nom_francais(tags) -> str | None:
    """Premier nom écrit en alphabet latin (certaines divisions n'ont que « arabe français »)."""
    for cle in ("name:fr", "name", "int_name", "name:en"):
        nom = re.sub(r"[\u0600-\u06ff]+", " ", tags.get(cle, "")).strip(" -/")
        nom = re.sub(r"^(Délégation|Gouvernorat|Secteur)( de la| de| du)? ", "", nom).strip()
        if re.fullmatch(r"[A-Za-zÀ-ÿ' ’-]{3,40}", nom):
            return nom
    return None


def main():
    lieux = {}
    lecteur = osmium.FileProcessor(str(ICI / "data" / "tunisia.osm.pbf"))
    for o in lecteur.with_filter(osmium.filter.KeyFilter("place", "boundary")):
        rang = RANGS.get(o.tags.get("place"))
        if o.is_node() and not (30.2 < o.location.lat < 37.6 and 7.4 < o.location.lon < 11.7):
            continue
        if rang is None and o.is_relation() and o.tags.get("boundary") == "administrative" \
                and o.tags.get("admin_level", "") >= "4":
            rang = 2
        nom = nom_francais(o.tags)
        if rang is None or not nom:
            continue
        population = int(re.sub(r"\D", "", o.tags.get("population", "")) or 0) if o.is_node() else 0
        lieux[nom] = min(lieux.get(nom, (9, 0)), (rang, -population))
    tries = sorted(lieux, key=lambda n: (lieux[n], n))
    sortie = ICI.parent / "routeassist" / "lexique.json"
    sortie.write_text(json.dumps(
        {"source": "OpenStreetMap contributors, ODbL",
         "villes": [n for n in tries if lieux[n][0] <= 1],
         "autres": [n for n in tries if lieux[n][0] > 1]}, ensure_ascii=False, indent=0), "utf-8")
    print({r: sum(v[0] == r for v in lieux.values()) for r in range(4)})
    print(tries[:130])


if __name__ == "__main__":
    main()
