"""Recherche de lieux en Tunisie avec Nominatim (OpenStreetMap)."""
import json
import re
import threading
import time
from dataclasses import asdict, dataclass

import requests

from . import config
from .comprehension import _mots
from .erreurs import LieuIntrouvable, PasInternet

INTERVALLE = 1.1  # règle d'usage de Nominatim : une requête par seconde au maximum
_verrou = threading.Lock()
_derniere_requete = 0.0

# Objets OSM qui ne sont pas des destinations (panneaux, limites de péage, etc.)
_EXCLUS = {("information", "guidepost"), ("highway", "toll_gantry"),
           ("barrier", "toll_booth"), ("highway", "motorway_junction")}
_ROUTIERE = {"routiere", "bus", "louage", "louages"}


@dataclass(frozen=True)
class Lieu:
    nom: str
    adresse: str
    lat: float
    lon: float
    type: str = ""


def variantes(lieu: str) -> list[str]:
    """Requêtes à essayer. « Gare » seule désigne la gare ferroviaire, que Nominatim
    trouve mieux avec l'expression « railway station »."""
    propre = re.sub(r"^(le |la |les |l['’])", "", lieu.strip(), flags=re.I).strip()
    requetes = []
    m = re.match(r"gare(?: ferroviaire| de train| sncft)?\s+(?:de la |de |du |d['’])?(.+)$",
                 propre, re.I)
    if m and not _mots(propre) & _ROUTIERE:
        requetes.append(f"railway station {m.group(1)}")
    requetes += [lieu.strip(), propre]
    return list(dict.fromkeys(r for r in requetes if r))


def _lire_cache() -> dict:
    try:
        return json.loads(config.CACHE_GEOCODAGE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def _ecrire_cache(cache: dict) -> None:
    try:
        config.CACHE_GEOCODAGE.parent.mkdir(exist_ok=True)
        config.CACHE_GEOCODAGE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
    except OSError:
        pass  # le cache est facultatif


def _interroger(requete: str) -> list[dict]:
    global _derniere_requete
    with _verrou:
        attente = _derniere_requete + INTERVALLE - time.monotonic()
        if attente > 0:
            time.sleep(attente)
        try:
            r = requests.get(
                f"{config.NOMINATIM_URL}/search",
                params={"q": requete, "format": "jsonv2", "limit": 10,
                        "countrycodes": config.PAYS, "accept-language": "fr"},
                headers={"User-Agent": config.USER_AGENT}, timeout=config.DELAI_RESEAU)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            raise PasInternet() from e
        finally:
            _derniere_requete = time.monotonic()


def _convertir(brut: dict) -> Lieu:
    adresse = brut["display_name"]
    return Lieu(brut.get("name") or adresse.split(",")[0], adresse,
                float(brut["lat"]), float(brut["lon"]), brut.get("type", ""))


def _villes_dabord(bruts: list[dict]) -> list[dict]:
    """« Tataouine » désigne la ville, pas le centre du gouvernorat, situé en plein désert.
    Le gouvernorat est retiré si une localité existe ; la délégation passe après elle."""
    if not any(b.get("category") == "place" for b in bruts):
        return bruts
    bruts = [b for b in bruts if b.get("addresstype") != "state"]
    return sorted(bruts, key=lambda b: b.get("addresstype") == "state_district")


def _garder(bruts: list[dict], gare_ferroviaire: bool) -> list[Lieu]:
    lieux, vus = [], set()
    for b in bruts:
        if (b.get("category"), b.get("type")) in _EXCLUS:
            continue
        if gare_ferroviaire and b.get("category") != "railway":
            continue
        lieu = _convertir(b)
        # Un même lieu est souvent décrit par plusieurs objets OSM voisins (environ 200 m).
        cle = (lieu.nom.lower(), round(lieu.lat / 0.002), round(lieu.lon / 0.002))
        if cle not in vus:
            vus.add(cle)
            lieux.append(lieu)
    return lieux


def chercher(lieu: str, maximum: int = 5) -> list[Lieu]:
    """Candidats pour un nom de lieu, du plus pertinent au moins pertinent."""
    lieu = " ".join(lieu.split())
    if not lieu:
        raise LieuIntrouvable(lieu)
    cle = lieu.lower()
    cache = _lire_cache()
    if cle in cache:
        return [Lieu(**x) for x in cache[cle]][:maximum]
    for requete in variantes(lieu):
        bruts = _interroger(requete)
        if not _mots(lieu) & {"gouvernorat", "delegation"}:
            bruts = _villes_dabord(bruts)
        trouves = _garder(bruts, requete.startswith("railway station "))
        if trouves:
            cache = _lire_cache()
            cache[cle] = [asdict(x) for x in trouves]
            _ecrire_cache(cache)
            return trouves[:maximum]
    raise LieuIntrouvable(lieu)
