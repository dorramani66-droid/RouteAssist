"""Parole vers texte avec Whisper, en local (faster-whisper, int8 sur processeur)."""
import io
from functools import lru_cache

import numpy as np

from . import config
from .erreurs import AudioInvalide, ModeleVocalIndisponible
from .lexique import indices_whisper

FREQUENCE = 16000
CONTEXTE = "Demande d'itinéraire routier en Tunisie. " + indices_whisper()
SEUIL_SILENCE = 0.003  # amplitude maximale d'un micro muet


@lru_cache(maxsize=1)
def charger_modele(nom: str):
    from faster_whisper import WhisperModel

    options = dict(device="cpu", compute_type="int8", cpu_threads=6,
                   download_root=str(config.DOSSIER_MODELES))
    try:
        # D'abord les fichiers locaux : aucun accès réseau après la première utilisation.
        return WhisperModel(nom, local_files_only=True, **options)
    except Exception:
        try:
            return WhisperModel(nom, **options)
        except Exception as e:
            raise ModeleVocalIndisponible() from e


def decoder(audio: bytes) -> np.ndarray:
    """Décode l'audio en mono 16 kHz et refuse un son vide, trop court ou muet."""
    from faster_whisper.audio import decode_audio

    if not audio:
        raise AudioInvalide()
    try:
        signal = decode_audio(io.BytesIO(audio), sampling_rate=FREQUENCE)
    except Exception as e:
        raise AudioInvalide() from e
    if len(signal) < FREQUENCE * 0.3:
        raise AudioInvalide("L'enregistrement est trop court. Réessayez.")
    if np.abs(signal).max() < SEUIL_SILENCE:
        raise AudioInvalide("Aucun son détecté. Vérifiez que le micro n'est pas coupé.")
    return signal


def transcrire(audio: bytes, modele: str | None = None) -> str:
    signal = decoder(audio)
    segments, _ = charger_modele(modele or config.WHISPER_MODELE).transcribe(
        signal, language="fr", beam_size=5, vad_filter=True, initial_prompt=CONTEXTE)
    texte = " ".join(s.text.strip() for s in segments).strip()
    if not texte:
        raise AudioInvalide("Aucune parole n'a été reconnue. Réessayez.")
    return texte
