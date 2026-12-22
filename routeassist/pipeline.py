"""Enchaînement des modules, partagé par l'interface et l'évaluation."""
import threading
import time
from contextlib import contextmanager

from . import comprehension, config, geocodage, instructions, itineraire, lexique, synthese, transcription
from .comprehension import RAPIDE, Demande
from .erreurs import DemandeIncomprise


@contextmanager
def chrono(temps: dict, nom: str):
    debut = time.perf_counter()
    try:
        yield
    finally:
        temps[nom] = round(time.perf_counter() - debut, 3)


def prechauffer() -> None:
    """Charge Whisper et Ollama en arrière-plan, pour une première demande plus rapide."""
    def whisper():
        try:
            transcription.charger_modele(config.WHISPER_MODELE)
        except Exception:
            pass  # l'erreur sera affichée lors de la première transcription

    for tache in (whisper, comprehension.precharger):
        threading.Thread(target=tache, daemon=True).start()


def fusionner(nouvelle: Demande, depart: str, destination: str, preference: str) -> Demande:
    """Complète une demande partielle avec le formulaire : dire « emmène-moi à Sfax »
    après un premier trajet change la destination et garde le reste."""
    if not nouvelle.depart and not nouvelle.destination:
        raise DemandeIncomprise()
    partielle = not (nouvelle.depart and nouvelle.destination)
    return Demande(nouvelle.depart or depart or None,
                   nouvelle.destination or destination or None,
                   nouvelle.preference or (preference if partielle else None) or RAPIDE)


def executer(audio: bytes) -> dict:
    """Chaîne complète sans intervention : le premier candidat est retenu pour chaque lieu."""
    temps: dict = {}
    with chrono(temps, "transcription"):
        texte = transcription.transcrire(audio)
    with chrono(temps, "comprehension"):
        demande = lexique.corriger(comprehension.comprendre(texte))
    if not (demande.depart and demande.destination):
        raise DemandeIncomprise()
    with chrono(temps, "geocodage"):
        depart = geocodage.chercher(demande.depart)[0]
        arrivee = geocodage.chercher(demande.destination)[0]
    with chrono(temps, "itineraire"):
        resultat = itineraire.calculer(depart, arrivee, demande.preference)
    with chrono(temps, "synthese"):
        voix = synthese.synthetiser(
            instructions.texte_a_lire(resultat.itineraires[0], demande.destination))
    temps["total"] = round(sum(temps.values()), 3)
    return {"texte": texte, "demande": demande, "resultat": resultat, "voix": voix, "temps": temps}
