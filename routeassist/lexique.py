"""Lexique de localités tunisiennes (OSM) : guide Whisper et corrige les noms mal entendus."""
import json
import re
import unicodedata
from dataclasses import replace
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from .comprehension import Demande

FICHIER = Path(__file__).with_name("lexique.json")
NOMBRE_INDICES = 40  # Whisper ne lit que les 224 derniers tokens de l'indice
SEUIL = 0.8
MARGE = 0.03  # avance exigée sur le deuxième nom le plus proche

_TYPE = re.compile(r"^((?:la |le |l['’])?(?:gare(?: routière| ferroviaire)?|aéroport|port|hôpital|"
                   r"médina|medina|centre(?:-ville)?|plage|université)\s+(?:de la |de |du |d['’])?)(.+)$",
                   re.I)
# Règles appliquées dans l'ordre : des graphies différentes d'un même son donnent la même clé.
_SONS = [(r"[^a-z]", ""), (r"dj", "j"), (r"g(?=[eiy])", "j"), (r"ch|sh", "S"), (r"ph", "f"),
         (r"[hx]", ""), (r"qu|q|c(?![eiy])", "k"), (r"c", "s"), (r"ou|oo|w", "u"), (r"y", "i"),
         (r"z", "s"), (r"(.)\1+", r"\1"), (r"(?<=..)e?s?$", "")]


def _charger() -> dict:
    return json.loads(FICHIER.read_text("utf-8"))


@lru_cache(maxsize=1)
def indices_whisper() -> str:
    return "Lieux : " + ", ".join(_charger()["villes"][:NOMBRE_INDICES]) + "."


def cle_sonore(nom: str) -> str:
    t = unicodedata.normalize("NFD", nom.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^(l['’]|le |la |les )", "", t)
    for motif, remplacement in _SONS:
        t = re.sub(motif, remplacement, t)
    return t


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    """{clé sonore: nom} ; en cas d'égalité, la localité la plus importante est gardée."""
    lexique = _charger()
    index: dict[str, str] = {}
    for nom in lexique["villes"] + lexique["autres"]:
        index.setdefault(cle_sonore(nom), nom)
    return index


@lru_cache(maxsize=1)
def _noms_exacts() -> set[str]:
    lexique = _charger()
    return {re.sub(r"^(l['’]|le |la |les )", "", n.lower())
            for n in lexique["villes"] + lexique["autres"]}


def corriger_lieu(lieu: str | None) -> str | None:
    """Remplace un nom inconnu par la localité qui se prononce presque pareil, sinon le garde."""
    if not lieu:
        return lieu
    m = _TYPE.match(lieu)
    prefixe, nom = m.groups() if m else ("", lieu)
    if re.sub(r"^(l['’]|le |la |les )", "", nom.lower()) in _noms_exacts():
        return lieu
    cle = cle_sonore(nom)
    if len(cle) < 3:
        return lieu
    if cle in _index():
        return prefixe + _index()[cle]
    scores = sorted(((SequenceMatcher(None, cle, k).ratio(), n) for k, n in _index().items()),
                    reverse=True)[:2]
    (premier, trouve), (second, _) = scores
    return prefixe + trouve if premier >= SEUIL and premier - second >= MARGE else lieu


def corriger(demande: Demande) -> Demande:
    return replace(demande, depart=corriger_lieu(demande.depart),
                   destination=corriger_lieu(demande.destination))
