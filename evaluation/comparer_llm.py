"""Compare les modèles Ollama sur le jeu de DÉVELOPPEMENT.

Usage : python -m evaluation.comparer_llm
"""
import json
import statistics
import time

from evaluation.mesures import cle_lieu
from routeassist.comprehension import comprendre, precharger
from routeassist.config import RACINE


def juger(p, d) -> dict:
    return {"depart": cle_lieu(p["depart"]) == cle_lieu(d.depart),
            "destination": cle_lieu(p["destination"]) == cle_lieu(d.destination),
            "preference": p["preference"] == d.preference}


def main():
    phrases = [p for p in json.loads((RACINE / "evaluation/phrases.json").read_text("utf-8"))
               if p["jeu"] == "dev"]
    resultats = {}
    for modele in ("qwen3:1.7b", "gemma3:4b"):
        precharger(modele)  # chargement hors mesure
        comprendre("De Tunis à Sfax.", modele)
        notes, temps = [], []
        for p in phrases:
            t = time.perf_counter()
            d = comprendre(p["texte"], modele)
            temps.append(time.perf_counter() - t)
            n = juger(p, d)
            notes.append(n)
            if not all(n.values()):
                print(f"[{modele}] ÉCHEC {p['id']} {p['texte']}\n   obtenu : {d}")
        resultats[modele] = {
            "phrases": len(notes),
            **{c: f"{sum(n[c] for n in notes)}/{len(notes)}" for c in notes[0]},
            "tout_correct": f"{sum(all(n.values()) for n in notes)}/{len(notes)}",
            "temps_median_s": round(statistics.median(temps), 2),
            "temps_max_s": round(max(temps), 2)}
    (RACINE / "evaluation/resultats/dev_llm.json").write_text(
        json.dumps(resultats, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(resultats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
