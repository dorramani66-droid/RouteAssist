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
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: comprehension.comprendre(t))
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


def test_suite_preference_seule_garde_lieux_et_homonyme(app, monkeypatch):
    ecrire(app)
    app.selectbox(key="choix_depart").set_value(1).run()
    recus = []
    monkeypatch.setattr(comprehension, "comprendre_suite",
                        lambda t, c: recus.append(c) or Demande(preference="rapide"))
    ecrire(app, "par le plus rapide")
    assert not erreurs(app)
    assert recus == [Demande("Sahloul", "Tunis", "court")]
    assert app.text_input(key="depart").value == "Sahloul"
    assert app.text_input(key="destination").value == "Tunis"
    assert app.metric[2].value == "Plus rapide"
    assert app.selectbox(key="choix_depart").value == 1
    assert any("Plus court → Plus rapide" in i.value for i in app.info)


def test_suite_nouveau_depart_oublie_lancien_homonyme(app, monkeypatch):
    ecrire(app)
    app.selectbox(key="choix_depart").set_value(1).run()
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande("Msaken"))
    ecrire(app, "je pars de Msaken")
    assert app.text_input(key="depart").value == "Msaken" and not app.selectbox
    assert any("Sahloul → Msaken" in i.value for i in app.info)


def test_suite_hors_sujet_ne_change_rien(app, monkeypatch):
    ecrire(app)
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande())
    ecrire(app, "merci")
    assert "pas compris" in erreurs(app)
    assert app.text_input(key="destination").value == "Tunis" and app.metric


def test_trajets_identiques_signales(app):
    ecrire(app)
    assert any("aussi le plus court" in m.value for m in app.markdown)
    assert app.radio(key="choix_trajet").options[0].startswith("Plus rapide et plus court")


def test_ecart_et_choix_entre_rapide_et_court(app, monkeypatch):
    def calculer(a, b, p):
        distance, duree = (10000, 1800) if p == "court" else (12500, 900)
        return Resultat([Itineraire(distance, duree, [(a.lat, a.lon), (distance, 0)],
                                    [Etape("arrive", "", "", 0)])], p)
    monkeypatch.setattr(itineraire, "calculer", calculer)
    ecrire(app)
    assert not erreurs(app)
    assert any("2,5 km de moins, mais prend 15 minutes de plus" in m.value for m in app.markdown)
    assert [o.split(" :")[0] for o in app.radio(key="choix_trajet").options] == \
        ["Plus court", "Plus rapide"]  # la préférence demandée d'abord
    assert app.metric[0].value == "10,0 km"
    app.radio(key="choix_trajet").set_value(1).run()
    assert app.metric[0].value == "12,5 km"
    # Une suite revient au trajet recommandé et l'impose aussi au navigateur.
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande(preference="rapide"))
    ecrire(app, "par le plus rapide")
    assert app.radio(key="choix_trajet").value == 0
    assert app.radio(key="choix_trajet").proto.set_value
