import json
from collections import Counter

import pytest

from evaluation import evaluer_suites as ev
from routeassist import comprehension
from routeassist.comprehension import Demande
from routeassist.config import RACINE
from routeassist.erreurs import OllamaIndisponible

PHRASES = json.loads(ev.FICHIER.read_text("utf-8"))
BASE = json.loads((RACINE / "evaluation/phrases.json").read_text("utf-8"))


def test_taille_et_separation():
    assert Counter(p["jeu"] for p in PHRASES) == {"dev": 16, "test": 24}
    assert len({p["id"] for p in PHRASES}) == len({p["texte"] for p in PHRASES}) == 40
    assert not {p["texte"] for p in PHRASES} & {p["texte"] for p in BASE}
    assert not any(p["texte"] in comprehension.CONSIGNE_SUITE for p in PHRASES if p["jeu"] == "test")


@pytest.mark.parametrize("p", PHRASES, ids=lambda p: p["id"])
def test_annotation_coherente(p):
    depart, destination, preference = p["en_cours"]
    assert depart and destination and preference in ("rapide", "court")
    if p["categorie"] == "hors_sujet":
        assert p["attendu"] is None
        return
    change = [a != b for a, b in zip(p["en_cours"], p["attendu"])]
    attendu = {"preference": [[False, False, True]], "depart": [[True, False, False]],
               "destination": [[False, True, False]],
               "remplacement": [[True, False, False], [False, True, False]],
               "deux_changements": [[True, False, True], [False, True, True]]}
    if p["categorie"] == "nouvelle_demande":
        assert change[:2] == [True, True]
    else:
        assert change in attendu[p["categorie"]]
    for lieu, nouveau in zip(p["attendu"][:2], change):
        assert not nouveau or lieu.split()[-1].lower() in p["texte"].lower()


def test_notation(monkeypatch):
    p = {"id": "x", "categorie": "preference", "texte": "court", "en_cours": ["A", "B", "rapide"],
         "attendu": ["A", "B", "court"]}
    hors = p | {"id": "y", "attendu": None}
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande(preference="court"))
    assert ev.mesurer([p, hors])["commandes_correctes"].startswith("1/2")
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande())
    assert ev.mesurer([p, hors])["commandes_correctes"].startswith("1/2")


def test_ollama_eteint_non_mesure(monkeypatch):
    def eteint(*a):
        raise OllamaIndisponible()
    monkeypatch.setattr(comprehension, "comprendre_suite", eteint)
    assert ev.mesurer(PHRASES[:1]) == ev.NON_MESURE
