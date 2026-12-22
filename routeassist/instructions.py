"""Traduction des manœuvres OSRM en phrases françaises."""
import re

from .itineraire import Etape, Itineraire

_DIRECTIONS = {
    "left": "tournez à gauche", "right": "tournez à droite",
    "slight left": "prenez légèrement à gauche", "slight right": "prenez légèrement à droite",
    "sharp left": "tournez franchement à gauche", "sharp right": "tournez franchement à droite",
    "straight": "continuez tout droit", "uturn": "faites demi-tour",
}
_COTES = {"left": "à gauche", "right": "à droite"}
_ORDINAUX = {1: "première", 2: "deuxième", 3: "troisième", 4: "quatrième", 5: "cinquième",
             6: "sixième", 7: "septième", 8: "huitième"}


def nom_lisible(nom: str) -> str:
    """Nom de rue prononçable en français ; vide s'il est écrit en arabe."""
    nom = nom.split(";")[0].strip()
    return nom if re.search(r"[A-Za-zÀ-ÿ0-9]", nom) and not re.search(r"[\u0600-\u06ff]", nom) else ""


def distance_lisible(metres: float) -> str:
    if metres < 950:
        pas = 10 if metres < 100 else 50
        return f"{max(pas, round(metres / pas) * pas)} mètres"
    km = metres / 1000
    if km >= 10:
        return f"{round(km)} kilomètres"
    texte = f"{km:.1f}".replace(".", ",").removesuffix(",0")
    return f"{texte} kilomètre{'s' if round(km, 1) >= 2 else ''}"


def duree_lisible(secondes: float) -> str:
    minutes = max(1, round(secondes / 60))
    h, m = divmod(minutes, 60)
    partie_m = f"{m} minute{'s' if m > 1 else ''}"
    if not h:
        return partie_m
    return f"{h} heure{'s' if h > 1 else ''}" + (f" {partie_m}" if m else "")


def _cote(direction: str) -> str:
    return next((v for k, v in _COTES.items() if k in direction), "")


def phrase(e: Etape) -> str:
    if e.type == "arrive":
        cote = _cote(e.direction)
        return "Vous êtes arrivé à destination" + (f", {cote}" if cote else "") + "."
    if e.type == "depart":
        base = "démarrez"
    elif e.type in ("roundabout", "rotary"):
        base = (f"au rond-point, prenez la {_ORDINAUX[e.sortie]} sortie"
                if e.sortie in _ORDINAUX else "traversez le rond-point")
    elif e.type in ("exit roundabout", "exit rotary"):
        base = "sortez du rond-point"
    elif e.type == "merge":
        base = "insérez-vous sur la voie"
    elif e.type == "on ramp":
        base = f"prenez la bretelle {_cote(e.direction)}".strip()
    elif e.type == "off ramp":
        base = f"prenez la sortie {_cote(e.direction)}".strip()
    elif e.type == "fork":
        base = f"à l'embranchement, restez {_cote(e.direction) or 'sur la voie principale'}"
    elif e.type == "end of road":
        base = f"au bout de la route, {_DIRECTIONS.get(e.direction, 'continuez')}"
    else:
        base = _DIRECTIONS.get(e.direction, "continuez")
    rue = nom_lisible(e.rue)
    if rue:
        base += f", {rue}"
    if e.distance >= 20:
        base += f", puis continuez sur {distance_lisible(e.distance)}"
    return base[0].upper() + base[1:] + "."


def _utile(e: Etape) -> bool:
    """Écarte les simples changements de nom de rue et les sorties de rond-point déjà annoncées."""
    if e.type in ("exit roundabout", "exit rotary"):
        return False
    return not (e.type in ("new name", "notification") and
                e.direction in ("", "straight", "slight left", "slight right"))


def phrases(trajet: Itineraire) -> list[str]:
    """Instructions, en ajoutant la distance des étapes écartées à la précédente."""
    gardees: list[Etape] = []
    for e in trajet.etapes:
        if _utile(e) or not gardees:
            gardees.append(e)
        else:
            p = gardees[-1]
            gardees[-1] = Etape(p.type, p.direction, p.rue, p.distance + e.distance, p.sortie)
    return [phrase(e) for e in gardees]


def texte_a_lire(trajet: Itineraire, destination: str) -> str:
    intro = (f"Itinéraire vers {nom_lisible(destination) or 'votre destination'}. "
             f"Distance : {distance_lisible(trajet.distance)}. "
             f"Durée estimée : {duree_lisible(trajet.duree)}.")
    return " ".join([intro, *phrases(trajet)])
