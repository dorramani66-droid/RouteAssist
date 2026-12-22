"""Demande vocale dans l'interface : AppTest ne simule pas le micro, on remplace le composant."""
import io

import streamlit as st

from routeassist import transcription
from routeassist.comprehension import Demande
from routeassist import comprehension
from routeassist.erreurs import AudioInvalide
from tests.test_app import app, ecrire, erreurs, lever  # noqa: F401


def test_voix_corrigee_et_traitee_une_seule_fois(app, monkeypatch):  # noqa: F811
    appels = []
    monkeypatch.setattr(st, "audio_input", lambda *a, **k: io.BytesIO(b"son"))
    monkeypatch.setattr(transcription, "transcrire", lambda b: appels.append(b) or "phrase")
    monkeypatch.setattr(comprehension, "comprendre", lambda t: Demande("Saloul", "Tunis", None))
    app.run()
    assert not erreurs(app) and app.text_input(key="depart").value == "Sahloul"
    assert any("Saloul" in i.value for i in app.info)
    app.run()
    assert len(appels) == 1 and app.metric


def test_micro_muet(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(st, "audio_input", lambda *a, **k: io.BytesIO(b""))
    monkeypatch.setattr(transcription, "transcrire", lever(AudioInvalide()))
    app.run()
    assert "micro" in erreurs(app)


def test_suite_a_la_voix(app, monkeypatch):  # noqa: F811
    ecrire(app)
    monkeypatch.setattr(st, "audio_input", lambda *a, **k: io.BytesIO(b"suite"))
    monkeypatch.setattr(transcription, "transcrire", lambda b: "plutôt à Gerba")
    monkeypatch.setattr(comprehension, "comprendre_suite", lambda t, c: Demande(None, "Gerba"))
    app.run()
    assert not erreurs(app)
    assert app.text_input(key="depart").value == "Sahloul"
    assert app.text_input(key="destination").value == "Djerba"  # corrigé par le lexique
    assert app.metric[2].value == "Plus court"
