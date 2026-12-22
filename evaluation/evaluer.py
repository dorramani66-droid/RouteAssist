"""Évaluation sur le jeu de TEST. Écrit un rapport JSON et Markdown dans evaluation/resultats.

Usage : python -m evaluation.evaluer [--toutes-voix]
Une mesure impossible (service éteint, audio absent) est notée « non mesurée ».
"""
import argparse
import json
import platform
import statistics
import subprocess
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from evaluation.generer_audio import DOSSIER as SYNTHESE
from evaluation.mesures import cle_lieu, lieu_present, wer
from routeassist import (comprehension, config, geocodage, instructions, itineraire, lexique,
                         synthese, transcription)
from routeassist.comprehension import COURT, RAPIDE, Demande
from routeassist.erreurs import ErreurRouteAssist, OllamaIndisponible
from routeassist.pipeline import chrono

REEL = config.RACINE / "evaluation" / "audio" / "reel"
CHAMPS = ("depart", "destination", "preference")
NON_MESURE = "non mesurée"


def part(valeurs) -> str:
    v = list(valeurs)
    return f"{sum(v)}/{len(v)} ({100 * sum(v) / len(v):.1f} %)" if v else NON_MESURE


def juger(p: dict, d: Demande) -> dict:
    notes = {c: cle_lieu(p[c]) == cle_lieu(getattr(d, c)) for c in CHAMPS[:2]}
    return notes | {"preference": p["preference"] == d.preference}


def materiel() -> dict:
    def ps(commande):
        try:
            return subprocess.run(["powershell", "-NoProfile", "-Command", commande],
                                  capture_output=True, text=True, timeout=20).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return "inconnu"
    return {"systeme": platform.platform(), "python": platform.python_version(),
            "processeur": ps("(Get-CimInstance Win32_Processor).Name"),
            "ram_go": ps("[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB)"),
            "gpu": ps("(Get-CimInstance Win32_VideoController).Name -join ', '")}


def evaluer_audio(fichiers: list[tuple[dict, Path]], temps: dict) -> dict | str:
    """Transcrit puis comprend : mesure aussi l'effet des erreurs de Whisper sur l'extraction."""
    if not fichiers:
        return NON_MESURE
    paires, lieux, notes, notes_brutes, details = [], [], [], [], []
    for p, chemin in fichiers:
        t, texte, erreur = {}, "", None
        try:
            with chrono(t, "transcription"):
                texte = transcription.transcrire(chemin.read_bytes())
        except ErreurRouteAssist as e:
            erreur = str(e)
        paires.append((p["texte"], texte))
        lieux += [lieu_present(p[c], texte) for c in CHAMPS[:2] if p[c]]
        demande = Demande()
        if texte:
            try:
                demande = comprehension.comprendre(texte)
            except OllamaIndisponible:
                demande = None
            except ErreurRouteAssist as e:
                erreur = str(e)
        if demande is not None:
            notes_brutes.append(all(juger(p, demande).values()))
            notes.append(all(juger(p, lexique.corriger(demande)).values()))
        temps[p["id"]].update(t)
        details.append({"id": p["id"], "voix": chemin.parent.name, "reference": p["texte"],
                        "transcription": texte, "erreur": erreur,
                        "demande_correcte": notes[-1] if demande is not None else None})
    return {"enregistrements": len(paires), "wer": round(wer(paires), 4),
            "phrases_exactes": part(wer([x]) == 0 for x in paires), "lieux_corrects": part(lieux),
            "demande_correcte_sans_lexique": part(notes_brutes),
            "demande_correcte_apres_transcription": part(notes), "details": details}


def evaluer_comprehension(phrases: list[dict], temps: dict) -> dict | str:
    comprehension.precharger()
    notes, details = [], []
    try:
        comprehension.comprendre("De Tunis à Sfax.")  # mise en route, hors mesure
        for p in phrases:
            try:
                with chrono(temps[p["id"]], "comprehension"):
                    d = comprehension.comprendre(p["texte"])
            except OllamaIndisponible:
                raise
            except ErreurRouteAssist:
                d = Demande("réponse invalide", "réponse invalide", None)
            n = juger(p, d)
            notes.append((p["categorie"], n))
            details.append({"id": p["id"], "texte": p["texte"], "attendu": {c: p[c] for c in CHAMPS},
                            "obtenu": {c: getattr(d, c) for c in CHAMPS}, "correct": all(n.values())})
    except OllamaIndisponible:
        return NON_MESURE
    categories = dict.fromkeys(c for c, _ in notes)
    return {**{c: part(n[c] for _, n in notes) for c in CHAMPS},
            "demande_entiere": part(all(n.values()) for _, n in notes),
            "par_categorie": {c: part(all(n.values()) for k, n in notes if k == c)
                              for c in categories}, "details": details}


def localiser(phrases: list[dict]) -> list[tuple]:
    """Géocode chaque couple de lieux annoté : [(phrase, durée, (départ, arrivée) ou erreur)]."""
    sortie = []
    with tempfile.TemporaryDirectory() as dossier:
        config.CACHE_GEOCODAGE = Path(dossier) / "geo.json"  # temps réels, sans l'ancien cache
        for p in phrases:
            if not (p["depart"] and p["destination"]):
                continue
            t = {}
            try:
                with chrono(t, "geocodage"):
                    lieux = tuple(geocodage.chercher(p[c])[0] for c in CHAMPS[:2])
            except ErreurRouteAssist as e:
                lieux = e
            sortie.append((p, t["geocodage"], lieux))
    return sortie


def evaluer_itineraires(localises: list[tuple], temps: dict) -> dict:
    """Compare les deux préférences sur chaque trajet (premier candidat retenu pour chaque lieu)."""
    details = []
    for p, duree, lieux in localises:
        t = temps[p["id"]]
        t["geocodage"] = duree
        ligne = {"id": p["id"], "trajet": f"{p['depart']} → {p['destination']}"}
        details.append(ligne)
        try:
            if isinstance(lieux, ErreurRouteAssist):
                raise lieux
            a, b = lieux
            ligne["adresses"] = [a.adresse, b.adresse]
            with chrono(t, "itineraire"):
                demande = itineraire.calculer(a, b, p["preference"])
            r = itineraire.calculer(a, b, RAPIDE)
            c = itineraire.calculer(a, b, COURT)
            with chrono(t, "synthese"):
                synthese.synthetiser(
                    instructions.texte_a_lire(demande.itineraires[0], p["destination"]))
        except ErreurRouteAssist as e:
            ligne["erreur"] = str(e)
            continue
        r0, c0 = r.itineraires[0], c.itineraires[0]
        ligne |= {"rapide_km": round(r0.distance / 1000, 2), "rapide_min": round(r0.duree / 60, 1),
                  "court_km": round(c0.distance / 1000, 2), "court_min": round(c0.duree / 60, 1),
                  "osrm_local": not (r.avertissement or c.avertissement),
                  "conforme": c0.distance <= r0.distance * 1.001 + 5
                  and r0.duree <= c0.duree * 1.001 + 5}
    ok = [d for d in details if "erreur" not in d]
    return {"trajets_calcules": part("erreur" not in d for d in details),
            "preferences_respectees": part(d["conforme"] for d in ok),
            "trajets_ou_les_deux_different": part(d["rapide_km"] - d["court_km"] > 0.1 for d in ok),
            "details": details}


def resumer_temps(temps: dict) -> dict:
    etapes = ("transcription", "comprehension", "geocodage", "itineraire", "synthese")
    series = {e: [t[e] for t in temps.values() if e in t] for e in etapes}
    series["total"] = [sum(t[e] for e in etapes) for t in temps.values() if all(e in t for e in etapes)]
    return {e: {"mesures": len(v), "mediane_s": round(statistics.median(v), 2),
                "max_s": round(max(v), 2)} if v else NON_MESURE for e, v in series.items()}


def en_markdown(r: dict) -> str:
    L = [f"# Évaluation du {r['date']}", "", "Jeu de test : 36 phrases, non utilisées pour régler l'application.",
         "", f"- Whisper : `{r['modeles']['whisper']}` ; Ollama : `{r['modeles']['ollama']}`",
         *(f"- {k} : {v}" for k, v in r["materiel"].items()), "", "## Transcription", "",
         "| Audio | Enregistrements | WER | Phrases exactes | Lieux corrects | Demande correcte sans correction | Demande correcte avec correction |",
         "|---|---|---|---|---|---|---|"]
    for nom, a in (("Voix de synthèse", r["audio_synthese"]), ("Voix réelles", r["audio_reel"])):
        L.append(f"| {nom} | {NON_MESURE} | | | | | |" if a == NON_MESURE else
                 f"| {nom} | {a['enregistrements']} | {100 * a['wer']:.1f} % | {a['phrases_exactes']} | "
                 f"{a['lieux_corrects']} | {a['demande_correcte_sans_lexique']} | {a['demande_correcte_apres_transcription']} |")
    L += ["", "## Compréhension (texte exact)", ""]
    c = r["comprehension"]
    if c == NON_MESURE:
        L.append(NON_MESURE)
    else:
        L += ["| Mesure | Résultat |", "|---|---|",
              *(f"| {k} | {c[k]} |" for k in (*CHAMPS, "demande_entiere")),
              *(f"| catégorie {k} | {v} |" for k, v in c["par_categorie"].items()), "", "Échecs :", ""]
        rates = [d for d in c["details"] if not d["correct"]]
        L += [f"- {d['id']} « {d['texte']} » : attendu {d['attendu']}, obtenu {d['obtenu']}"
              for d in rates] or ["- aucun"]
    i = r["itineraires"]
    L += ["", "## Itinéraires", "", *(f"- {k} : {v}" for k, v in i.items() if k != "details"), "",
          "Les adresses retenues automatiquement sont dans le JSON : le succès du calcul ne prouve "
          "pas que le bon homonyme a été choisi.", "",
          "| Trajet | Rapide | Court |", "|---|---|---|"]
    for d in i["details"]:
        L.append(f"| {d['trajet']} | {d['erreur']} | |" if "erreur" in d else
                 f"| {d['trajet']} | {d['rapide_km']} km, {d['rapide_min']} min | "
                 f"{d['court_km']} km, {d['court_min']} min |")
    L += ["", "## Temps de réponse", "", "Modèles déjà chargés. Le géocodage interroge Nominatim "
          "(1 requête par seconde au maximum), sauf pour un lieu déjà vu pendant l'évaluation.", "",
          "| Étape | Mesures | Médiane | Maximum |", "|---|---|---|---|"]
    for k, v in r["temps"].items():
        L.append(f"| {k} | {NON_MESURE} | | |" if v == NON_MESURE else
                 f"| {k} | {v['mesures']} | {v['mediane_s']} s | {v['max_s']} s |")
    return "\n".join(L) + "\n"


def main():
    arguments = argparse.ArgumentParser(description="Évaluation de RouteAssist")
    arguments.add_argument("--toutes-voix", action="store_true",
                           help="chaque phrase avec chaque voix de synthèse (trois fois plus long)")
    toutes = arguments.parse_args().toutes_voix
    phrases = [p for p in json.loads((config.RACINE / "evaluation/phrases.json").read_text("utf-8"))
               if p["jeu"] == "test"]
    voix = sorted(d for d in SYNTHESE.iterdir() if d.is_dir()) if SYNTHESE.exists() else []
    synth = [(p, v / f"{p['id']}.wav") for i, p in enumerate(phrases) if voix
             for v in (voix if toutes else [voix[i % len(voix)]])]
    reel = [(p, f) for p in phrases for f in sorted(REEL.glob(f"*/{p['id']}.wav"))]
    temps, sans_chrono = defaultdict(dict), defaultdict(dict)

    print("Compréhension…", flush=True)
    comp = evaluer_comprehension(phrases, temps)
    print("Transcription…", flush=True)
    if synth or reel:
        transcription.charger_modele(config.WHISPER_MODELE)
    # Le géocodage attend le réseau, Whisper occupe le processeur : ils se gênent peu.
    with ThreadPoolExecutor(1) as fond:
        localises = fond.submit(localiser, phrases)
        audio_synthese = evaluer_audio(synth, temps)
        audio_reel = evaluer_audio(reel, sans_chrono)
        localises = localises.result()
    print("Itinéraires…", flush=True)
    maintenant = datetime.now()
    rapport = {"date": maintenant.strftime("%d/%m/%Y %H:%M"),
               "modeles": {"whisper": config.WHISPER_MODELE, "ollama": config.OLLAMA_MODELE},
               "materiel": materiel(), "audio_synthese": audio_synthese, "audio_reel": audio_reel,
               "comprehension": comp, "itineraires": evaluer_itineraires(localises, temps),
               "temps": resumer_temps(temps), "temps_par_phrase": temps}
    base = config.RACINE / "evaluation" / "resultats" / f"rapport_{maintenant:%Y-%m-%d_%H%M}"
    base.with_suffix(".json").write_text(json.dumps(rapport, ensure_ascii=False, indent=1), "utf-8")
    base.with_suffix(".md").write_text(en_markdown(rapport), "utf-8")
    print(en_markdown(rapport))
    print(f"Rapport : {base}.md")


if __name__ == "__main__":
    main()
