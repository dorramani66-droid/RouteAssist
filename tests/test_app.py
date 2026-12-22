"""L'interface complète, avec les services simulés."""
import pytest
from streamlit.testing.v1 import AppTest

from routeassist import comprehension, geocodage, itineraire, pipeline, synthese
from routeassist.comprehension import Demande
from routeassist.config import RACINE
from routeassist.erreurs import (DemandeIncomprise, LieuIntrouvable, OllamaIndisponible,
                                 OsrmIndisponible, PasInternet, SyntheseIndisponible)
from routeassist.geocodage import Lieu
from routeassist.itineraire import Etape, Itineraire, Resultat


def lever(e):
    def f(*a, **k):
        raise e
    return f


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(pipeline, "prechauffer", lambda: None)
    monkeypatch.setattr(comprehension, "comprendre", lambda t: Demande("Sahloul", "Tunis", "court"))
    monkeypatch.setattr(geocodage, "chercher", lambda n: [
        Lieu(n, f"{n} {i}", 35 + len(n) / 10 + i, 10) for i in range(2 if n == "Sahloul" else 1)])

    def calculer(a, b, p):
        t = [Itineraire(1000 * k, 600 * k, [(a.lat, a.lon), (b.lat, b.lon)],
                        [Etape("depart", "", "", 1000 * k), Etape("arrive", "", "", 0)]) for k in (1, 2)]
        return Resultat(t, p)
    monkeypatch.setattr(itineraire, "calculer", calculer)
    monkeypatch.setattr(synthese, "synthetiser", lambda t: b"RIFF")
    return AppTest.from_file(str(RACINE / "app.py"), default_timeout=30).run()


def bouton(app, nom):
    return next(b for b in app.button if b.label == nom)


def ecrire(app, texte="demande"):
    app.text_input(key="ecrit").set_value(texte)
    return bouton(app, "Analyser la demande").click().run()


def erreurs(app):
    assert not app.exception
    return " ".join(e.value for e in app.error)


def test_parcours_complet(app):
    ecrire(app)
    assert not erreurs(app)
    assert app.text_input(key="depart").value == "Sahloul"
    assert [m.value for m in app.metric] == ["1,0 km", "10 minutes", "Plus court"]
    assert len(app.selectbox) == 1  # Sahloul est ambigu
    app.radio(key="choix_trajet").set_value(1).run()
    assert app.metric[0].value == "2,0 km"
    bouton(app, "Écouter les instructions").click().run()
    assert not erreurs(app)


def test_changer_de_destination(app, monkeypatch):
    ecrire(app)
    monkeypatch.setattr(comprehension, "comprendre", lambda t: Demande(None, "Sfax", None))
    ecrire(app, "plutôt à Sfax")
    assert app.text_input(key="depart").value == "Sahloul"
    assert app.text_input(key="destination").value == "Sfax"
    assert app.metric[2].value == "Plus court"


def test_depart_manquant(app, monkeypatch):
    monkeypatch.setattr(comprehension, "comprendre", lambda t: Demande(None, "Sfax", None))
    ecrire(app)
    assert "départ" in app.warning[0].value and not app.metric


def test_ollama_eteint_puis_formulaire_manuel(app, monkeypatch):
    monkeypatch.setattr(comprehension, "comprendre", lever(OllamaIndisponible()))
    ecrire(app)
    assert "Ollama" in erreurs(app)
    app.text_input(key="depart").set_value("Sfax")
    app.text_input(key="destination").set_value("Tunis")
    bouton(app, "Calculer l'itinéraire").click().run()
    assert not erreurs(app) and app.metric


@pytest.mark.parametrize("module, nom, exc, attendu", [
    (comprehension, "comprendre", DemandeIncomprise(), "pas compris"),
    (geocodage, "chercher", LieuIntrouvable("Xyz"), "Xyz"),
    (geocodage, "chercher", PasInternet(), "internet"),
    (itineraire, "calculer", OsrmIndisponible(), "Docker"),
    (itineraire, "calculer", RuntimeError("détail interne"), "inattendue")])
def test_pannes(app, monkeypatch, module, nom, exc, attendu):
    monkeypatch.setattr(module, nom, lever(exc))
    ecrire(app)
    texte = erreurs(app)
    assert attendu in texte and "détail interne" not in texte and not app.metric


def test_voix_indisponible(app, monkeypatch):
    ecrire(app)
    import streamlit as st
    st.cache_data.clear()
    monkeypatch.setattr(synthese, "synthetiser", lever(SyntheseIndisponible()))
    bouton(app, "Écouter les instructions").click().run()
    assert "lecture vocale" in erreurs(app) and app.metric
