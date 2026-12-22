"""Compare les modèles Whisper sur le jeu de DÉVELOPPEMENT (voix de synthèse).

Usage : python -m evaluation.comparer_whisper
"""
import json
import statistics
import time

from evaluation.generer_audio import DOSSIER
from evaluation.mesures import lieu_present, wer
from routeassist.config import RACINE
from routeassist.transcription import charger_modele, transcrire


def main():
    phrases = [p for p in json.loads((RACINE / "evaluation/phrases.json").read_text("utf-8"))
               if p["jeu"] == "dev"]
    voix = sorted(d.name for d in DOSSIER.iterdir())
    resultats = {}
    for modele in ("base", "small"):
        charger_modele(modele)
        paires, temps, lieux = [], [], []
        for i, p in enumerate(phrases):
            audio = (DOSSIER / voix[i % len(voix)] / f"{p['id']}.wav").read_bytes()
            t = time.perf_counter()
            texte = transcrire(audio, modele)
            temps.append(time.perf_counter() - t)
            paires.append((p["texte"], texte))
            lieux += [lieu_present(p[c], texte) for c in ("depart", "destination") if p[c]]
            print(f"[{modele}] {p['id']} {texte}")
        resultats[modele] = dict(phrases=len(paires), wer=round(wer(paires), 4),
                                 lieux_corrects=f"{sum(lieux)}/{len(lieux)}",
                                 temps_median_s=round(statistics.median(temps), 2),
                                 temps_max_s=round(max(temps), 2))
    chemin = RACINE / "evaluation/resultats/dev_whisper.json"
    chemin.write_text(json.dumps(resultats, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(resultats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
