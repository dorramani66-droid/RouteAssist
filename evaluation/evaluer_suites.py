"""Évaluation des commandes de suite, séparée de celle des demandes de base.

Usage : python -m evaluation.evaluer_suites [--jeu dev|test]
Le jeu « dev » sert à régler la consigne et n'écrit aucun rapport.
"""
import argparse
import json
import statistics
from datetime import datetime

from evaluation.evaluer import CHAMPS, NON_MESURE, juger, materiel, part
from evaluation.mesures import wer
from routeassist import comprehension, config, lexique, synthese, transcription
from routeassist.comprehension import Demande
from routeassist.erreurs import DemandeIncomprise, ErreurRouteAssist, OllamaIndisponible
from routeassist.pipeline import chrono, fusionner

FICHIER = config.RACINE / "evaluation" / "phrases_suites.json"


def lire(jeu: str) -> list[dict]:
    return [p for p in json.loads(FICHIER.read_text("utf-8")) if p["jeu"] == jeu]


def appliquer(texte: str, en_cours: Demande, vocal: bool) -> Demande | None:
    """Trajet obtenu après la commande, ou None si elle n'est pas comprise (trajet inchangé)."""
    try:
        nouvelle = comprehension.comprendre_suite(texte, en_cours)
        if vocal:
            nouvelle = lexique.corriger(nouvelle)
        return fusionner(nouvelle, en_cours.depart, en_cours.destination, en_cours.preference)
    except DemandeIncomprise:
        return None


def correct(p: dict, obtenu: Demande | None) -> bool:
    if p["attendu"] is None or obtenu is None:
        return p["attendu"] is None and obtenu is None
    return all(juger(dict(zip(CHAMPS, p["attendu"])), obtenu).values())


def mesurer(phrases: list[dict], textes: dict | None = None) -> dict | str:
    """textes : transcriptions par identifiant ; par défaut, la phrase exacte."""
    details, temps = [], []
    try:
        for p in phrases:
            t, texte = {}, p["texte"] if textes is None else textes[p["id"]]
            with chrono(t, "comprehension"):
                d = appliquer(texte, Demande(*p["en_cours"]), textes is not None)
            temps.append(t["comprehension"])
            details.append({"id": p["id"], "categorie": p["categorie"], "reference": p["texte"],
                            "texte": texte, "en_cours": p["en_cours"], "attendu": p["attendu"],
                            "obtenu": d and [d.depart, d.destination, d.preference],
                            "correct": correct(p, d)})
    except OllamaIndisponible:
        return NON_MESURE
    categories = dict.fromkeys(d["categorie"] for d in details)
    return {"commandes_correctes": part(d["correct"] for d in details),
            "par_categorie": {c: part(d["correct"] for d in details if d["categorie"] == c)
                              for c in categories},
            "mediane_s": round(statistics.median(temps), 2), "details": details}


def transcrire(phrases: list[dict]) -> dict | None:
    """Dit chaque phrase avec une voix de synthèse, à tour de rôle, puis la transcrit."""
    try:
        voix = synthese.voix_disponibles()
        if not voix:
            return None
        textes = {}
        for i, p in enumerate(phrases):
            son = synthese.synthetiser(p["texte"], voix[i % len(voix)])
            try:
                textes[p["id"]] = transcription.transcrire(son)
            except ErreurRouteAssist:
                textes[p["id"]] = ""
        return textes
    except ErreurRouteAssist:
        return None


def en_markdown(r: dict) -> str:
    L = [f"# Commandes de suite, évaluation du {r['date']}", "",
         f"Jeu de test : {r['phrases']} commandes de `phrases_suites.json`, non utilisées pour régler la consigne.",
         "Une commande est correcte si le trajet obtenu (départ, destination, préférence) est entièrement juste. "
         "Hors sujet : le trajet doit rester inchangé.", "",
         f"- Whisper : `{r['modeles']['whisper']}` ; Ollama : `{r['modeles']['ollama']}`",
         *(f"- {k} : {v}" for k, v in r["materiel"].items()),
         f"- WER, voix de synthèse : {r['wer_synthese']}", "- Voix réelles : non mesurées"]
    for titre, m in (("Texte exact", r["texte_exact"]),
                     ("Voix de synthèse, après Whisper et lexique", r["voix_synthese"])):
        L += ["", f"## {titre}", ""]
        if m == NON_MESURE:
            L.append(NON_MESURE)
            continue
        L += ["| Mesure | Résultat |", "|---|---|",
              f"| commandes correctes | {m['commandes_correctes']} |",
              *(f"| catégorie {k} | {v} |" for k, v in m["par_categorie"].items()),
              f"| temps médian de compréhension | {m['mediane_s']} s |", "", "Échecs :", ""]
        L += [f"- {d['id']} « {d['texte']} » (en cours {d['en_cours']}) : attendu {d['attendu']}, "
              f"obtenu {d['obtenu']}" for d in m["details"] if not d["correct"]] or ["- aucun"]
    return "\n".join(L) + "\n"


def main():
    arguments = argparse.ArgumentParser(description="Évaluation des commandes de suite")
    arguments.add_argument("--jeu", choices=("dev", "test"), default="test")
    jeu = arguments.parse_args().jeu
    phrases = lire(jeu)
    comprehension.precharger()
    exact = mesurer(phrases)
    if jeu == "dev":
        if exact == NON_MESURE:
            print(NON_MESURE)
            return
        print(exact["commandes_correctes"])
        for d in exact["details"]:
            if not d["correct"]:
                print(d["id"], d["texte"], "| attendu", d["attendu"], "| obtenu", d["obtenu"])
        return
    textes = transcrire(phrases)
    maintenant = datetime.now()
    rapport = {"date": maintenant.strftime("%d/%m/%Y %H:%M"), "phrases": len(phrases),
               "modeles": {"whisper": config.WHISPER_MODELE, "ollama": config.OLLAMA_MODELE},
               "materiel": materiel(), "texte_exact": exact,
               "wer_synthese": f"{100 * wer([(p['texte'], textes[p['id']]) for p in phrases]):.1f} %"
               if textes else NON_MESURE,
               "voix_synthese": mesurer(phrases, textes) if textes else NON_MESURE}
    base = config.RACINE / "evaluation" / "resultats" / f"rapport_suites_{maintenant:%Y-%m-%d_%H%M}"
    base.with_suffix(".json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), "utf-8")
    base.with_suffix(".md").write_text(en_markdown(rapport), "utf-8")
    print(en_markdown(rapport))
    print(f"Rapport : {base}.md")


if __name__ == "__main__":
    main()
