"""Réglages de l'application, modifiables par variables d'environnement ou .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")


def _lire(nom: str, defaut: str) -> str:
    return os.getenv(nom, "").strip() or defaut


OLLAMA_URL = _lire("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODELE = _lire("OLLAMA_MODELE", "qwen3:1.7b")
OLLAMA_DELAI = 120  # le premier appel charge le modèle en mémoire

WHISPER_MODELE = _lire("WHISPER_MODELE", "small")
DOSSIER_MODELES = RACINE / "modeles"

NOMINATIM_URL = _lire("NOMINATIM_URL", "https://nominatim.openstreetmap.org").rstrip("/")
USER_AGENT = _lire("USER_AGENT", "assistant-navigation-etudiant/1.0")
PAYS = "tn"
CACHE_GEOCODAGE = RACINE / "cache" / "geocodage.json"

OSRM_RAPIDE_URL = _lire("OSRM_RAPIDE_URL", "http://127.0.0.1:5001").rstrip("/")
OSRM_COURT_URL = _lire("OSRM_COURT_URL", "http://127.0.0.1:5002").rstrip("/")
OSRM_PUBLIC_URL = _lire("OSRM_PUBLIC_URL", "https://router.project-osrm.org").rstrip("/")

DELAI_RESEAU = 15
