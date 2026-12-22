"""Compréhension d'une demande en français avec un modèle local servi par Ollama."""
import json
import re
import unicodedata
from dataclasses import dataclass

import requests

from . import config
from .erreurs import DemandeIncomprise, OllamaIndisponible

RAPIDE, COURT = "rapide", "court"

SCHEMA = {
    "type": "object",
    "properties": {
        "est_un_trajet": {"type": "boolean"},
        "depart": {"type": ["string", "null"]},
        "destination": {"type": ["string", "null"]},
        "preference": {"type": "string", "enum": ["rapide", "court", "aucune"]},
    },
    "required": ["est_un_trajet", "depart", "destination", "preference"],
}

CONSIGNE = """Tu extrais les informations d'une demande de trajet routier en Tunisie, dictée en français.
Réponds uniquement en JSON avec :
- est_un_trajet : true si la personne demande un trajet ou indique son point de départ, sinon false.
- depart : lieu d'où part la personne (« de X », « depuis X », « je suis à X », « je pars de X »). null s'il n'est pas dit ou si c'est sa position actuelle.
- destination : lieu où elle veut aller (« à X », « vers X », « jusqu'à X »). null s'il n'est pas dit.
- preference : "rapide" si elle veut gagner du temps ou est pressée ; "court" si elle veut le moins de distance ou de kilomètres ; "aucune" si elle n'exprime rien.
Règles :
- Recopie les noms de lieux comme dans la phrase, avec leur type (gare, aéroport, port, hôpital, médina) et sans la préposition.
- N'invente jamais un lieu absent de la phrase.
- Si la personne se corrige (« non », « pardon »), garde seulement la dernière version.
Exemples :
« Je suis à Korba et je voudrais aller à la gare de Grombalia, vite. » -> {"est_un_trajet": true, "depart": "Korba", "destination": "gare de Grombalia", "preference": "rapide"}
« Vers Ksar Hellal depuis Moknine, la distance la plus faible. » -> {"est_un_trajet": true, "depart": "Moknine", "destination": "Ksar Hellal", "preference": "court"}
« Emmène-moi à Téboulba. » -> {"est_un_trajet": true, "depart": null, "destination": "Téboulba", "preference": "aucune"}
« Je pars de Korba. » -> {"est_un_trajet": true, "depart": "Korba", "destination": null, "preference": "aucune"}
« Qui a gagné le match ? » -> {"est_un_trajet": false, "depart": null, "destination": null, "preference": "aucune"}"""

_POSITION = re.compile(r"^(ici|(ma |la )?position( actuelle)?|(ma )?localisation( actuelle)?)$", re.I)


@dataclass(frozen=True)
class Demande:
    depart: str | None = None
    destination: str | None = None
    preference: str | None = None  # RAPIDE, COURT ou None si non exprimée


def _mots(texte: str) -> set[str]:
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return set(re.findall(r"[a-z0-9]+", t))


def _lieu(valeur, phrase: str) -> str | None:
    """Nettoie un lieu ; rejette tout lieu dont les mots ne figurent pas dans la phrase."""
    if not isinstance(valeur, str):
        return None
    valeur = valeur.strip(" .,;!?«»\"")
    if not valeur or valeur.lower() in ("null", "none", "aucun", "aucune") or _POSITION.match(valeur):
        return None
    importants = {m for m in _mots(valeur) if len(m) > 2}
    return valeur if importants and importants <= _mots(phrase) else None


def interpreter(reponse: str, phrase: str) -> Demande:
    try:
        d = json.loads(reponse)
        if not isinstance(d, dict):
            raise ValueError
    except ValueError as e:
        raise DemandeIncomprise() from e
    if not d.get("est_un_trajet"):
        return Demande()
    depart, destination = _lieu(d.get("depart"), phrase), _lieu(d.get("destination"), phrase)
    if not depart and not destination:
        return Demande()
    pref = d.get("preference")
    return Demande(depart, destination, pref if pref in (RAPIDE, COURT) else None)


def comprendre(phrase: str, modele: str | None = None) -> Demande:
    """Analyse la phrase. Les champs non exprimés restent à None."""
    if not phrase.strip():
        raise DemandeIncomprise()
    corps = {
        "model": modele or config.OLLAMA_MODELE,
        "messages": [{"role": "system", "content": CONSIGNE},
                     {"role": "user", "content": f"« {phrase.strip()} »"}],
        "format": SCHEMA, "stream": False, "keep_alive": "30m",
        "options": {"temperature": 0, "seed": 1, "num_ctx": 2048, "num_predict": 200},
    }
    if corps["model"].startswith("qwen3"):
        corps["think"] = False
    try:
        r = requests.post(f"{config.OLLAMA_URL}/api/chat", json=corps, timeout=config.OLLAMA_DELAI)
    except requests.RequestException as e:
        raise OllamaIndisponible() from e
    if r.status_code == 404:
        raise OllamaIndisponible(f"Le modèle « {corps['model']} » n'est pas installé. "
                                 f"Lancez : ollama pull {corps['model']}")
    if not r.ok:
        raise OllamaIndisponible()
    try:
        contenu = r.json()["message"]["content"]
    except (ValueError, KeyError, TypeError) as e:
        raise DemandeIncomprise() from e
    return interpreter(contenu, phrase)


def precharger(modele: str | None = None) -> bool:
    """Charge le modèle en mémoire ; le premier chargement peut dépasser deux minutes."""
    try:
        return requests.post(f"{config.OLLAMA_URL}/api/generate", timeout=400, json={
            "model": modele or config.OLLAMA_MODELE, "keep_alive": "30m",
            "options": {"num_ctx": 2048}}).ok
    except requests.RequestException:
        return False
