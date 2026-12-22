"""Synthèse vocale française hors ligne avec les voix Windows (SAPI)."""
import sys
import tempfile
from pathlib import Path

from .erreurs import SyntheseIndisponible

_CATEGORIES = (
    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices",
    r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices",
)
_FRANCAIS = "40c"  # code langue Windows fr-FR
_CREER_FICHIER = 3  # SSFMCreateForWrite
_WAV_22KHZ_16BIT_MONO = 22


def _voix(client) -> dict:
    """Voix françaises installées : {prénom: jeton SAPI}."""
    trouvees = {}
    for categorie in _CATEGORIES:
        try:
            cat = client.Dispatch("SAPI.SpObjectTokenCategory")
            cat.SetId(categorie, False)
            for jeton in cat.EnumerateTokens():
                langues = (jeton.GetAttribute("Language") or "").lower().split(";")
                if _FRANCAIS in langues:
                    prenom = jeton.GetDescription().replace("Microsoft ", "").split()[0]
                    trouvees.setdefault(prenom, jeton)
        except Exception:  # catégorie absente sur ce poste
            continue
    return trouvees


def _avec_sapi(action):
    """Exécute action(client COM) ; COM doit être initialisé dans chaque thread Streamlit."""
    if sys.platform != "win32":
        raise SyntheseIndisponible()
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    try:
        return action(win32com.client)
    except SyntheseIndisponible:
        raise
    except Exception as e:
        raise SyntheseIndisponible() from e
    finally:
        pythoncom.CoUninitialize()


def voix_disponibles() -> list[str]:
    return _avec_sapi(lambda client: list(_voix(client)))


def synthetiser(texte: str, voix: str | None = None, vitesse: int = 0) -> bytes:
    """Renvoie un WAV. vitesse : de -10 (lent) à 10 (rapide)."""
    if not texte.strip():
        raise SyntheseIndisponible("Il n'y a aucun texte à lire.")

    def action(client):
        voix_fr = _voix(client)
        jeton = voix_fr.get(voix) if voix else next(iter(voix_fr.values()), None)
        if jeton is None:
            raise SyntheseIndisponible("Aucune voix française n'est installée dans Windows. "
                                       "Les instructions restent affichées.")
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "voix.wav"
            flux = client.Dispatch("SAPI.SpFileStream")
            flux.Format.Type = _WAV_22KHZ_16BIT_MONO
            flux.Open(str(chemin), _CREER_FICHIER)
            try:
                parleur = client.Dispatch("SAPI.SpVoice")
                parleur.Voice = jeton
                parleur.Rate = vitesse
                parleur.AudioOutputStream = flux
                parleur.Speak(texte)
            finally:
                flux.Close()
            return chemin.read_bytes()

    return _avec_sapi(action)
