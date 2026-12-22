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


def rep_suite(**k):
    return json.dumps({"modifie_le_trajet": True, "depart": None, "destination": None,
                       "preference": "aucune"} | k)


def test_suite_partielle():
    assert c.interpreter_suite(rep_suite(preference="court"), "moins de kilomètres") == \
        c.Demande(preference=c.COURT)
    assert c.interpreter_suite(rep_suite(depart="Sousse", destination="Sfax"), "plutôt à Sfax") == \
        c.Demande(None, "Sfax")  # Sousse n'est pas dans la phrase
    assert c.interpreter_suite(rep_suite(modifie_le_trajet=False, preference="court"), "merci") == \
        c.Demande()
    with pytest.raises(DemandeIncomprise):
        c.interpreter_suite("[1]", "x")


@pytest.mark.parametrize("phrase, attendu", [
    ("Par le plus court.", c.COURT), ("la route la plus courte", c.COURT),
    ("le plus vite possible", c.RAPIDE), ("pas le plus rapide, le plus court", None),
    ("je suis pressée", None)])
def test_preference_dite_mot_pour_mot(phrase, attendu):
    assert c._preference_explicite(phrase) == attendu


def test_suite_transmet_le_trajet_affiche(monkeypatch):
    envois = []

    class Rep:
        status_code, ok = 200, True

        def json(self):
            return {"message": {"content": rep_suite(destination="Sfax")}}
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: envois.append(json) or Rep())
    assert c.comprendre_suite("à Sfax", c.Demande("Sousse", "Tunis", c.COURT)).destination == "Sfax"
    message = envois[0]["messages"][1]["content"]
    assert "Sousse" in message and "Tunis" in message


def test_suite_ollama_eteint(monkeypatch):
    def echec(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(requests, "post", echec)
    with pytest.raises(OllamaIndisponible):
        c.comprendre_suite("à Sfax", c.Demande("Sousse", "Tunis"))


@pytest.mark.integration
def test_suites_reelles():
    trajet = c.Demande("Sahloul", "Sousse", c.RAPIDE)
    assert c.comprendre_suite("Par le plus court.", trajet) == c.Demande(preference=c.COURT)
    assert c.comprendre_suite("Plutôt à Monastir.", trajet) == c.Demande(None, "Monastir")
    assert c.comprendre_suite("Je pars de Msaken.", trajet) == c.Demande("Msaken")
