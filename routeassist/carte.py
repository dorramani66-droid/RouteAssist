"""Carte Leaflet produite avec Folium."""
from html import escape

import folium

from .geocodage import Lieu
from .itineraire import Itineraire

CENTRE_TUNISIE = (34.5, 9.8)
BLEU, ORANGE, GRIS, GRIS_FONCE = "#1a56db", "#e8590c", "#6b7280", "#1f2937"


def creer_carte(depart: Lieu | None = None, arrivee: Lieu | None = None,
                itineraires: list[Itineraire] = (), choisi: int = 0,
                rapide: int | None = None, court: int | None = None) -> folium.Map:
    """rapide et court : positions des deux trajets à distinguer parmi les itinéraires."""
    carte = folium.Map(location=CENTRE_TUNISIE, zoom_start=6)
    # Le trajet choisi passe au-dessus des variantes. Le plus court, en pointillé, est tracé en
    # dernier : le plus rapide reste visible dessous sur les portions communes.
    for i in sorted(range(len(itineraires)), key=lambda i: (i == court, i == rapide, i == choisi)):
        actif = i == choisi
        style = dict(color=BLEU if actif else GRIS, weight=6 if actif else 4,
                     opacity=0.9 if actif else 0.6)
        nom = f"Itinéraire {i + 1}"
        if i == rapide:
            nom = "Plus rapide et plus court" if i == court else "Plus rapide"
            style = dict(color=BLEU, weight=9 if actif else 6, opacity=0.8)
        elif i == court:
            nom = "Plus court"
            style = dict(color=ORANGE, weight=6 if actif else 4, opacity=1, dash_array="10 12")
        elif actif and rapide is not None:
            style["color"] = GRIS_FONCE
        folium.PolyLine(itineraires[i].trace, tooltip=nom, **style).add_to(carte)
    for lieu, couleur, titre in ((depart, "green", "Départ"), (arrivee, "red", "Destination")):
        if lieu:
            folium.Marker((lieu.lat, lieu.lon), tooltip=f"{titre} : {escape(lieu.nom)}",
                          icon=folium.Icon(color=couleur)).add_to(carte)
    points = [p for t in itineraires for p in t.trace]
    points += [(x.lat, x.lon) for x in (depart, arrivee) if x]
    if points:
        lats, lons = zip(*points)
        carte.fit_bounds([(min(lats), min(lons)), (max(lats), max(lons))], max_zoom=15,
                         padding=(40, 40))  # les épingles dépassent des points
    return carte
