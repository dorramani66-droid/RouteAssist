from pathlib import Path

from evaluation import evaluer as ev
from routeassist import comprehension
from routeassist.comprehension import Demande
from routeassist.erreurs import OllamaIndisponible

P = {"id": "x", "texte": "De Sfax à la gare de Tunis", "categorie": "complete",
     "depart": "Sfax", "destination": "gare de Tunis", "preference": None}


def test_juger():
    assert all(ev.juger(P, Demande("Sfax", "la gare de Tunis")).values())
    assert ev.juger(P, Demande("Sfax", "Tunis", "court")) == {
        "depart": True, "destination": False, "preference": False}


def test_rien_a_mesurer_nest_pas_un_score(monkeypatch):
    def eteint(*a):
        raise OllamaIndisponible()
    monkeypatch.setattr(comprehension, "precharger", lambda: False)
    monkeypatch.setattr(comprehension, "comprendre", eteint)
    assert ev.evaluer_comprehension([P], {"x": {}}) == ev.NON_MESURE
    assert ev.evaluer_audio([], {}) == ev.NON_MESURE
    assert ev.part([]) == ev.NON_MESURE
    assert ev.resumer_temps({})["total"] == ev.NON_MESURE


def test_audio_illisible_compte_comme_erreur(tmp_path: Path):
    f = tmp_path / "x.wav"
    f.write_bytes(b"rien")
    r = ev.evaluer_audio([(P, f)], {"x": {}})
    assert r["wer"] == 1 and r["demande_correcte_apres_transcription"].startswith("0/1")
