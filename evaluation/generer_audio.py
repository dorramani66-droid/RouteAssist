"""Génère les phrases en WAV avec les voix françaises de Windows.

Usage : python -m evaluation.generer_audio
"""
import json

from routeassist.config import RACINE
from routeassist.synthese import synthetiser, voix_disponibles

DOSSIER = RACINE / "evaluation" / "audio" / "synthese"


def main():
    phrases = json.loads((RACINE / "evaluation" / "phrases.json").read_text(encoding="utf-8"))
    for voix in voix_disponibles():
        dossier = DOSSIER / voix
        dossier.mkdir(parents=True, exist_ok=True)
        for p in phrases:
            (dossier / f"{p['id']}.wav").write_bytes(synthetiser(p["texte"], voix))
        print(f"{voix} : {len(phrases)} fichiers")


if __name__ == "__main__":
    main()
