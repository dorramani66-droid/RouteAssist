"""Carte Leaflet produite avec Folium."""
from html import escape

import folium

from .geocodage import Lieu
from .itineraire import Itineraire

CENTRE_TUNISIE = (34.5, 9.8)


def creer_carte(depart: Lieu | None = None, arrivee: Lieu | None = None,
                itineraires: list[Itineraire] = (), choisi: int = 0) -> folium.Map:
    carte = folium.Map(location=CENTRE_TUNISIE, zoom_start=6)
    # Le trajet choisi est tracé en dernier, au-dessus des autres.
    for i in sorted(range(len(itineraires)), key=lambda i: i == choisi):
        actif = i == choisi
        folium.PolyLine(itineraires[i].trace, color="#1a56db" if actif else "#6b7280",
                        weight=6 if actif else 4, opacity=0.9 if actif else 0.6,
                        tooltip=f"Itinéraire {i + 1}").add_to(carte)
    for lieu, couleur, titre in ((depart, "green", "Départ"), (arrivee, "red", "Destination")):
        if lieu:
            folium.Marker((lieu.lat, lieu.lon), tooltip=f"{titre} : {escape(lieu.nom)}",
                          icon=folium.Icon(color=couleur)).add_to(carte)
    points = [p for t in itineraires for p in t.trace]
    points += [(x.lat, x.lon) for x in (depart, arrivee) if x]
    if points:
        lats, lons = zip(*points)
        carte.fit_bounds([(min(lats), min(lons)), (max(lats), max(lons))], max_zoom=15)
    return carte
