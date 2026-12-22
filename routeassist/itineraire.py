"""Calcul d'itinéraires routiers avec OSRM."""
from dataclasses import dataclass, field

import requests

from . import config
from .comprehension import COURT, RAPIDE
from .erreurs import ErreurRouteAssist, ItineraireImpossible, OsrmIndisponible
from .geocodage import Lieu

ECART_MAX_ROUTE = 2000  # mètres entre le lieu demandé et la route la plus proche


@dataclass(frozen=True)
class Etape:
    type: str
    direction: str
    rue: str
    distance: float  # mètres à parcourir après la manœuvre
    sortie: int | None = None  # numéro de sortie d'un rond-point


@dataclass(frozen=True)
class Itineraire:
    distance: float  # mètres
    duree: float  # secondes, sans le trafic
    trace: list = field(repr=False)  # [(lat, lon), ...]
    etapes: list = field(repr=False)


@dataclass(frozen=True)
class Resultat:
    itineraires: list  # le premier est celui recommandé
    preference: str
    avertissement: str | None = None


@dataclass(frozen=True)
class Comparaison:
    trajets: list  # celui de la préférence demandée, puis l'autre, puis les variantes
    rapide: int | None  # positions dans trajets, égales si c'est le même tracé
    court: int | None  # None si ce calcul a échoué
    preference: str
    avertissement: str | None = None
    garanti: bool = True  # faux si le serveur public, qui n'optimise que la durée, a servi


def _lire_route(route: dict) -> Itineraire:
    etapes = [Etape(e["maneuver"]["type"], e["maneuver"].get("modifier", ""),
                    e.get("name", "") or e.get("ref", ""), e["distance"], e["maneuver"].get("exit"))
              for troncon in route["legs"] for e in troncon["steps"]]
    trace = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
    return Itineraire(route["distance"], route["duration"], trace, etapes)


def _interroger(url: str, depart: Lieu, arrivee: Lieu, delai: float) -> list[Itineraire]:
    points = f"{depart.lon},{depart.lat};{arrivee.lon},{arrivee.lat}"
    try:
        r = requests.get(f"{url}/route/v1/driving/{points}",
                         params={"alternatives": "3", "steps": "true", "overview": "full",
                                 "geometries": "geojson"},
                         headers={"User-Agent": config.USER_AGENT}, timeout=delai)
        reponse = r.json()
    except (requests.RequestException, ValueError) as e:
        raise OsrmIndisponible() from e
    code = reponse.get("code")
    if code in ("NoRoute", "NoSegment"):
        raise ItineraireImpossible()
    if code != "Ok":
        raise OsrmIndisponible()
    if any(p["distance"] > ECART_MAX_ROUTE for p in reponse["waypoints"]):
        raise ItineraireImpossible("L'un des lieux est trop loin d'une route praticable.")
    return [_lire_route(x) for x in reponse["routes"]]


def calculer(depart: Lieu, arrivee: Lieu, preference: str | None = None) -> Resultat:
    """Itinéraires triés selon la préférence (« rapide » si elle n'est pas exprimée)."""
    preference = preference or RAPIDE
    if (depart.lat, depart.lon) == (arrivee.lat, arrivee.lon):
        raise ItineraireImpossible("Le départ et la destination sont identiques.")
    url = config.OSRM_COURT_URL if preference == COURT else config.OSRM_RAPIDE_URL
    avertissement = None
    try:
        trajets = _interroger(url, depart, arrivee, 10)
    except OsrmIndisponible:
        # Secours en ligne. Ce serveur n'optimise que la durée.
        trajets = _interroger(config.OSRM_PUBLIC_URL, depart, arrivee, config.DELAI_RESEAU)
        avertissement = "Le serveur OSRM local est arrêté : calcul fait par le serveur public."
        if preference == COURT:
            avertissement += " Le trajet le plus court n'est pas garanti."
    cle = (lambda t: t.distance) if preference == COURT else (lambda t: t.duree)
    return Resultat(sorted(trajets, key=cle), preference, avertissement)


def _identiques(a: Itineraire, b: Itineraire) -> bool:
    """Même route, même si les deux serveurs n'arrondissent pas sa longueur pareil."""
    return a.trace == b.trace and abs(a.distance - b.distance) <= 5 + a.distance / 1000


def comparer(depart: Lieu, arrivee: Lieu, preference: str | None = None) -> Comparaison:
    """Calcule le trajet le plus rapide et le plus court, pour les montrer ensemble."""
    demande = calculer(depart, arrivee, preference)
    try:
        autre = calculer(depart, arrivee, RAPIDE if demande.preference == COURT else COURT)
    except ErreurRouteAssist:
        avis = "L'autre trajet n'a pas pu être calculé : la comparaison est indisponible."
        court = demande.preference == COURT
        return Comparaison(demande.itineraires, None if court else 0, 0 if court else None,
                           demande.preference, " ".join(filter(None, (demande.avertissement, avis))),
                           garanti=not demande.avertissement)
    tous = demande.itineraires + autre.itineraires
    rapide = min(tous, key=lambda t: (t.duree, t.distance))
    court = min(tous, key=lambda t: (t.distance, t.duree))
    trajets = []
    for t in ([court, rapide] if demande.preference == COURT else [rapide, court]) + demande.itineraires:
        if not any(_identiques(t, x) for x in trajets):
            trajets.append(t)
    position = {id(t): next(i for i, x in enumerate(trajets) if _identiques(t, x))
                for t in (rapide, court)}
    avis = [r.avertissement for r in (demande, autre) if r.avertissement]
    return Comparaison(trajets, position[id(rapide)], position[id(court)], demande.preference,
                       max(avis, key=len, default=None), garanti=not avis)
