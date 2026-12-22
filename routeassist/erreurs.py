"""Erreurs métier. Leur texte est affiché tel quel à l'utilisateur."""


class ErreurRouteAssist(Exception):
    """Erreur prévue, avec un message compréhensible en français."""

    message = "Une erreur est survenue."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)


class AudioInvalide(ErreurRouteAssist):
    message = "L'enregistrement est vide ou illisible. Réessayez en parlant près du micro."


class ModeleVocalIndisponible(ErreurRouteAssist):
    message = ("Le modèle Whisper n'a pas pu être chargé. Une connexion internet est "
               "nécessaire lors de la première utilisation.")


class OllamaIndisponible(ErreurRouteAssist):
    message = ("Ollama ne répond pas. Lancez l'application Ollama, ou remplissez "
               "le départ et la destination à la main.")


class DemandeIncomprise(ErreurRouteAssist):
    message = "Je n'ai pas compris la demande. Reformulez-la ou remplissez le formulaire."


class LieuIntrouvable(ErreurRouteAssist):
    def __init__(self, lieu: str):
        self.lieu = lieu
        super().__init__(f"Lieu introuvable en Tunisie : « {lieu} ». "
                         "Vérifiez le nom ou ajoutez la ville.")


class PasInternet(ErreurRouteAssist):
    message = "Le service de localisation est injoignable. Vérifiez votre connexion internet."


class ItineraireImpossible(ErreurRouteAssist):
    message = "Aucun itinéraire routier n'a été trouvé entre ces deux lieux."


class OsrmIndisponible(ErreurRouteAssist):
    message = ("Le service d'itinéraires est injoignable. Vérifiez que Docker est lancé "
               "et que les conteneurs OSRM sont démarrés.")


class SyntheseIndisponible(ErreurRouteAssist):
    message = "La lecture vocale est indisponible. Les instructions restent affichées."
