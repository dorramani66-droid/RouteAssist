import io
import wave
from types import SimpleNamespace

import numpy as np
import pytest

from evaluation.mesures import cle_lieu, erreurs_mots, lieu_present, wer
from routeassist import synthese, transcription
from routeassist.erreurs import AudioInvalide, ModeleVocalIndisponible, SyntheseIndisponible


def wav(signal, frequence=16000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(frequence)
        w.writeframes((np.asarray(signal) * 32767).astype("<i2").tobytes())
    return b.getvalue()


BRUIT = np.sin(np.arange(16000) / 10) * 0.5


@pytest.mark.parametrize("audio, message", [
    (b"", "vide"), (b"pas un son", "illisible"),
    (wav(BRUIT[:1000]), "trop court"), (wav(np.zeros(16000)), "Aucun son")])
def test_audio_refuse(audio, message):
    with pytest.raises(AudioInvalide, match=message):
        transcription.decoder(audio)


def faux_modele(*textes):
    segs = [SimpleNamespace(text=t) for t in textes]
    return lambda nom: SimpleNamespace(transcribe=lambda *a, **k: (iter(segs), None))


def test_segments_assembles(monkeypatch):
    monkeypatch.setattr(transcription, "charger_modele", faux_modele(" De Sfax", " à Tunis. "))
    assert transcription.transcrire(wav(BRUIT)) == "De Sfax à Tunis."


def test_aucune_parole(monkeypatch):
    monkeypatch.setattr(transcription, "charger_modele", faux_modele())
    with pytest.raises(AudioInvalide, match="Aucune parole"):
        transcription.transcrire(wav(BRUIT))


def test_modele_absent(monkeypatch):
    import faster_whisper

    def echec(*a, **k):
        raise OSError("hors ligne")
    monkeypatch.setattr(faster_whisper, "WhisperModel", echec)
    with pytest.raises(ModeleVocalIndisponible):
        transcription.charger_modele.__wrapped__("inexistant")


def test_synthese_texte_vide_ou_sans_voix(monkeypatch):
    with pytest.raises(SyntheseIndisponible):
        synthese.synthetiser("  ")
    monkeypatch.setattr(synthese, "_voix", lambda c: {})
    with pytest.raises(SyntheseIndisponible):
        synthese.synthetiser("Bonjour")


def test_mesures():
    assert erreurs_mots("de Sfax à Tunis", "De Sfax, a tunis !") == (0, 4)
    assert erreurs_mots("a b c", "a x c d") == (2, 3)
    assert wer([("a b", "a b"), ("a b", "a")]) == 0.25
    assert cle_lieu("la gare de Sousse") == cle_lieu("gare Sousse")
    assert cle_lieu(None) is None
    assert lieu_present("Hammam-Lif", "je suis à Hammam Lif.")
    assert not lieu_present("Sfax", "de Sousse à Tunis")


@pytest.mark.integration
def test_aller_retour_reel():
    audio = synthese.synthetiser("Je veux aller de Monastir à Tunis.")
    texte = transcription.transcrire(audio)
    assert "tunis" in texte.lower() and "monastir" in texte.lower()
