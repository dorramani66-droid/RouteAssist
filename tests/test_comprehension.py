import json

import pytest
import requests

from routeassist import comprehension as c
from routeassist.erreurs import DemandeIncomprise, OllamaIndisponible


def rep(**k):
    return json.dumps({"est_un_trajet": True, "depart": None, "destination": None,
                       "preference": "aucune"} | k)


def test_demande_complete():
    d = c.interpreter(rep(depart="Sahloul", destination="gare de Sousse", preference="rapide"),
                      "De Sahloul à la gare de Sousse, vite")
    assert d == c.Demande("Sahloul", "gare de Sousse", c.RAPIDE)


def test_lieu_invente_rejete():
    assert c.interpreter(rep(depart="Tunis", destination="Sfax"), "Je vais à Sfax") == \
        c.Demande(None, "Sfax", None)


@pytest.mark.parametrize("v", ["", "null", "ma position actuelle", "ici", 3, "?"])
def test_depart_sans_lieu(v):
    phrase = "ici depuis ma position actuelle à Sfax"
    assert c.interpreter(rep(depart=v, destination="Sfax"), phrase).depart is None


def test_hors_sujet():
    assert c.interpreter(rep(est_un_trajet=False, depart="Tunis"), "Tunis") == c.Demande()


@pytest.mark.parametrize("brut", ["pas du json", "[1]", ""])
def test_reponse_invalide(brut):
    with pytest.raises(DemandeIncomprise):
        c.interpreter(brut, "x")


def test_phrase_vide():
    with pytest.raises(DemandeIncomprise):
        c.comprendre("  ")


@pytest.mark.parametrize("exc", [requests.ConnectionError, requests.Timeout])
def test_ollama_eteint(monkeypatch, exc):
    def echec(*a, **k):
        raise exc()
    monkeypatch.setattr(requests, "post", echec)
    with pytest.raises(OllamaIndisponible):
        c.comprendre("De Tunis à Sfax")


def test_modele_non_installe(monkeypatch):
    r = requests.Response()
    r.status_code = 404
    monkeypatch.setattr(requests, "post", lambda *a, **k: r)
    with pytest.raises(OllamaIndisponible, match="ollama pull"):
        c.comprendre("De Tunis à Sfax")


@pytest.mark.integration
def test_exemple_du_cahier():
    d = c.comprendre("Je veux aller de Sahloul à la gare de Sousse par le chemin le plus rapide.")
    assert d.depart == "Sahloul" and "gare de Sousse" in d.destination and d.preference == c.RAPIDE
