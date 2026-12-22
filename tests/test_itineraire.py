import pytest
import requests

from routeassist import config, itineraire as it
from routeassist.erreurs import ItineraireImpossible, OsrmIndisponible
from routeassist.geocodage import Lieu
from routeassist.instructions import texte_ecart

A, B = Lieu("A", "A", 35.84, 10.59), Lieu("B", "B", 35.83, 10.64)


def route(distance, duree):
    return {"distance": distance, "duration": duree,
            "geometry": {"coordinates": [[10.59, 35.84], [10.64, 35.83]]},
            "legs": [{"steps": [{"maneuver": {"type": "depart"}, "name": "", "ref": "P1",
                                 "distance": distance}]}]}


def simuler(monkeypatch, *routes, code="Ok", ecart=5, pannes=()):
    appels = []

    class Rep:
        def json(self):
            return {"code": code, "routes": list(routes), "waypoints": [{"distance": ecart}] * 2}

    def get(url, **k):
        appels.append(url)
        if any(url.startswith(p) for p in pannes):
            raise requests.ConnectionError()
        return Rep()
    monkeypatch.setattr(requests, "get", get)
    return appels


def test_tri_et_serveur_selon_preference(monkeypatch):
    appels = simuler(monkeypatch, route(100, 90), route(150, 60))
    assert it.calculer(A, B, "rapide").itineraires[0].duree == 60
    assert it.calculer(A, B, "court").itineraires[0].distance == 100
    assert appels[0].startswith(config.OSRM_RAPIDE_URL)
    assert appels[1].startswith(config.OSRM_COURT_URL)
    assert "10.59,35.84;10.64,35.83" in appels[0]


def test_defaut_rapide_et_lecture(monkeypatch):
    simuler(monkeypatch, route(100, 90))
    r = it.calculer(A, B)
    assert r.preference == "rapide" and r.avertissement is None
    assert r.itineraires[0].trace[0] == (35.84, 10.59)
    assert r.itineraires[0].etapes[0].rue == "P1"


def test_secours_public_signale(monkeypatch):
    simuler(monkeypatch, route(1, 1), pannes=(config.OSRM_RAPIDE_URL, config.OSRM_COURT_URL))
    assert "public" in it.calculer(A, B, "rapide").avertissement
    assert "pas garanti" in it.calculer(A, B, "court").avertissement


def test_tout_en_panne(monkeypatch):
    simuler(monkeypatch, pannes=("http",))
    with pytest.raises(OsrmIndisponible):
        it.calculer(A, B)


@pytest.mark.parametrize("k", [{"code": "NoRoute"}, {"ecart": 50000}])
def test_pas_de_route(monkeypatch, k):
    simuler(monkeypatch, route(1, 1), **k)
    with pytest.raises(ItineraireImpossible):
        it.calculer(A, B)


def test_lieux_identiques():
    with pytest.raises(ItineraireImpossible, match="identiques"):
        it.calculer(A, A)


@pytest.mark.integration
def test_court_jamais_plus_long_que_rapide():
    villes = {"Sousse": (35.8288, 10.6405), "Tunis": (36.8065, 10.1815), "Sfax": (34.7398, 10.7600),
              "Kairouan": (35.6712, 10.1005), "Gafsa": (34.4250, 8.7842), "Béja": (36.7256, 9.1817)}
    lieux = [Lieu(n, n, *c) for n, c in villes.items()]
    differents = 0
    for a in lieux:
        for b in lieux:
            if a == b:
                continue
            rapide, court = (it.calculer(a, b, p) for p in ("rapide", "court"))
            assert rapide.avertissement is None and court.avertissement is None
            r, c = rapide.itineraires[0], court.itineraires[0]
            print(f"{a.nom}->{b.nom} rapide {r.distance/1000:.1f} km {r.duree/60:.0f} min | "
                  f"court {c.distance/1000:.1f} km {c.duree/60:.0f} min")
            assert c.distance <= r.distance * 1.001 + 5
            assert r.duree <= c.duree * 1.001 + 5
            differents += c.distance < r.distance - 100
    assert differents > 0


def trajet(distance, duree, trace=None):
    return it.Itineraire(distance, duree, trace or [(distance, duree)], [])


def simuler_calculs(monkeypatch, rapide, court):
    """Chaque argument est la liste des trajets renvoyés, un Resultat ou une erreur."""
    def calculer(a, b, preference=None):
        r = court if preference == "court" else rapide
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, it.Resultat) else it.Resultat(r, preference or "rapide")
    monkeypatch.setattr(it, "calculer", calculer)


def test_comparer_deux_trajets(monkeypatch):
    r, variante, c = trajet(145900, 6600), trajet(150000, 7000), trajet(135500, 11460)
    simuler_calculs(monkeypatch, [r, variante], [c])
    x = it.comparer(A, B, "rapide")
    assert x.trajets == [r, c, variante] and (x.rapide, x.court) == (0, 1)
    assert texte_ecart(x) == "Le plus court fait 10,4 km de moins, mais prend 81 minutes de plus."
    x = it.comparer(A, B, "court")
    assert x.trajets == [c, r] and (x.rapide, x.court) == (1, 0)


def test_comparer_meme_trace(monkeypatch):
    # Les deux serveurs peuvent arrondir différemment la longueur d'une même route.
    simuler_calculs(monkeypatch, [trajet(1000, 60, [A, B])], [trajet(999.9, 60.1, [A, B])])
    x = it.comparer(A, B)
    assert len(x.trajets) == 1 and x.rapide == x.court == 0
    assert "aussi le plus court" in texte_ecart(x)


def test_comparer_presque_identiques(monkeypatch):
    simuler_calculs(monkeypatch, [trajet(56222, 2595)], [trajet(56215, 2613)])
    texte = texte_ecart(it.comparer(A, B))
    assert "presque identiques" in texte and "0,0" not in texte


@pytest.mark.parametrize("court, attendu", [
    (trajet(9500, 1020), "0,5 km de moins, mais prend moins d'une minute"),
    (trajet(9950, 1200), "moins de 100 mètres de moins, mais prend 3 minutes")])
def test_ecart_faible_dun_seul_cote(monkeypatch, court, attendu):
    simuler_calculs(monkeypatch, [trajet(10000, 1000)], [court])
    assert attendu in texte_ecart(it.comparer(A, B))


def test_comparer_serveur_public_ne_garantit_pas(monkeypatch):
    t = [trajet(1000, 60)]
    simuler_calculs(monkeypatch, it.Resultat(t, "rapide", "Public."),
                    it.Resultat(t, "court", "Public. Pas garanti."))
    x = it.comparer(A, B, "rapide")
    assert x.avertissement == "Public. Pas garanti." and not x.garanti
    assert "aussi le plus court" not in texte_ecart(x) and "peut exister" in texte_ecart(x)


@pytest.mark.parametrize("preference, positions", [("rapide", (0, None)), ("court", (None, 0))])
def test_comparer_second_calcul_en_echec(monkeypatch, preference, positions):
    calculs = {"rapide": [trajet(1000, 60)], "court": [trajet(900, 90)]}
    calculs["court" if preference == "rapide" else "rapide"] = OsrmIndisponible()
    simuler_calculs(monkeypatch, **calculs)
    x = it.comparer(A, B, preference)
    assert (x.rapide, x.court) == positions and len(x.trajets) == 1
    assert "indisponible" in x.avertissement and texte_ecart(x) is None


@pytest.mark.integration
def test_comparer_reel():
    sousse, tunis = Lieu("S", "S", 35.8288, 10.6405), Lieu("T", "T", 36.8065, 10.1815)
    x = it.comparer(sousse, tunis, "court")
    assert x.garanti and x.court == 0 and x.rapide == 1
    assert x.trajets[0].distance < x.trajets[1].distance - 1000
    assert x.trajets[0].duree > x.trajets[1].duree + 60
