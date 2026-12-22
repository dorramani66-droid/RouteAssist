import pytest

from routeassist import instructions as i
from routeassist.carte import creer_carte
from routeassist.geocodage import Lieu
from routeassist.itineraire import Etape, Itineraire


@pytest.mark.parametrize("m, attendu", [
    (3, "10 mètres"), (84, "80 mètres"), (430, "450 mètres"), (949, "950 mètres"),
    (960, "1 kilomètre"), (1540, "1,5 kilomètre"), (2040, "2 kilomètres"), (12700, "13 kilomètres")])
def test_distance(m, attendu):
    assert i.distance_lisible(m) == attendu


@pytest.mark.parametrize("s, attendu", [
    (10, "1 minute"), (600, "10 minutes"), (3600, "1 heure"), (3595, "1 heure"),
    (7500, "2 heures 5 minutes")])
def test_duree(s, attendu):
    assert i.duree_lisible(s) == attendu


@pytest.mark.parametrize("e, attendu", [
    (Etape("turn", "left", "Avenue Bourguiba", 300), "Tournez à gauche, Avenue Bourguiba, puis continuez sur 300 mètres."),
    (Etape("turn", "right", "شارع محمد", 5), "Tournez à droite."),
    (Etape("roundabout", "right", "", 0, 2), "Au rond-point, prenez la deuxième sortie."),
    (Etape("roundabout", "right", "", 0), "Traversez le rond-point."),
    (Etape("fork", "slight left", "", 0), "À l'embranchement, restez à gauche."),
    (Etape("arrive", "right", "", 0), "Vous êtes arrivé à destination, à droite."),
    (Etape("inconnu", "", "", 0), "Continuez.")])
def test_phrases(e, attendu):
    assert i.phrase(e) == attendu


def test_etapes_inutiles_fusionnees():
    t = Itineraire(700, 60, [], [Etape("depart", "", "", 200), Etape("new name", "straight", "X", 300),
                                 Etape("arrive", "", "", 0)])
    assert i.phrases(t) == ["Démarrez, puis continuez sur 500 mètres.", "Vous êtes arrivé à destination."]
    texte = i.texte_a_lire(t, "تونس")
    assert "votre destination" in texte and "700 mètres" in texte


def test_carte():
    a, b = Lieu("<b>A</b>", "", 35.8, 10.5), Lieu("B", "", 35.9, 10.6)
    t = Itineraire(1, 1, [(35.8, 10.5), (35.9, 10.6)], [])
    html = creer_carte(a, b, [t, t], 1).get_root().render()
    assert html.count("L.polyline(") == 2 and html.count("L.marker(") == 2
    assert "<b>A</b>" not in html
    assert "L.map(" in creer_carte().get_root().render()


def test_carte_rapide_et_court():
    a, b = Lieu("A", "", 35.8, 10.5), Lieu("B", "", 35.9, 10.6)
    t = Itineraire(1, 1, [(35.8, 10.5), (35.9, 10.6)], [])
    html = creer_carte(a, b, [t, t, t], 0, rapide=0, court=1).get_root().render()
    assert html.count("L.polyline(") == 3
    # Le plus court est tracé après le plus rapide, en pointillé.
    assert html.index("#6b7280") < html.index("#1a56db") < html.index("#e8590c")
    assert html.count('"dashArray": "10 12"') == 1
    html = creer_carte(a, b, [t], 0, rapide=0, court=0).get_root().render()
    assert "Plus rapide et plus court" in html and "#e8590c" not in html
