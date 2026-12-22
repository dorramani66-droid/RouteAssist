"""Enregistre vos voix pour évaluer Whisper en conditions réelles.

Usage : python -m evaluation.enregistrer prenom
Les fichiers restent sur ce PC (dossier ignoré par Git).
"""
import json
import re
import sys
import wave

import numpy as np

from routeassist.config import RACINE

FREQUENCE = 16000


def enregistrer(sd) -> np.ndarray:
    blocs = []
    with sd.InputStream(samplerate=FREQUENCE, channels=1, dtype="int16",
                        callback=lambda donnees, *_: blocs.append(donnees.copy())):
        input("  Enregistrement en cours... Entrée pour arrêter ")
    return np.concatenate(blocs) if blocs else np.zeros((0, 1), "int16")


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[\w-]+", sys.argv[1]):
        sys.exit("Usage : python -m evaluation.enregistrer prenom")
    import sounddevice as sd

    dossier = RACINE / "evaluation" / "audio" / "reel" / sys.argv[1]
    dossier.mkdir(parents=True, exist_ok=True)
    phrases = [p for p in json.loads((RACINE / "evaluation/phrases.json").read_text("utf-8"))
               if p["jeu"] == "test"]
    for n, p in enumerate(phrases, 1):
        chemin = dossier / f"{p['id']}.wav"
        if chemin.exists():
            continue
        while True:
            print(f"\n[{n}/{len(phrases)}] {p['texte']}")
            if input("  Entrée pour commencer, q pour quitter : ").strip().lower() == "q":
                return
            son = enregistrer(sd)
            if len(son) < FREQUENCE or np.abs(son.astype(int)).max() < 300:
                print("  Son trop court ou trop faible, recommencez.")
                continue
            if input("  Entrée pour garder, r pour refaire : ").strip().lower() != "r":
                break
        with wave.open(str(chemin), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(FREQUENCE)
            w.writeframes(son.tobytes())
    print("\nToutes les phrases sont enregistrées.")


if __name__ == "__main__":
    main()
