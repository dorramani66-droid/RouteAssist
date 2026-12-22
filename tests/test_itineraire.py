import pytest
import requests

from routeassist import config, itineraire as it
from routeassist.erreurs import ItineraireImpossible, OsrmIndisponible
from routeassist.geocodage import Lieu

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
