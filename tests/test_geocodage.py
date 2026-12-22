import pytest
import requests

from routeassist import config, geocodage as g
from routeassist.erreurs import LieuIntrouvable, PasInternet


@pytest.fixture(autouse=True)
def isole(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_GEOCODAGE", tmp_path / "c" / "geo.json")
    monkeypatch.setattr(g, "INTERVALLE", 0)


def brut(nom, cat="place", typ="city", lat=35.0, lon=10.0):
    return {"name": nom, "display_name": f"{nom}, Tunisie", "category": cat, "type": typ,
            "lat": str(lat), "lon": str(lon)}


def simuler(monkeypatch, reponses):
    appels = []

    def faux(q):
        appels.append(q)
        return reponses.get(q, [])
    monkeypatch.setattr(g, "_interroger", faux)
    return appels


def test_variantes():
    assert g.variantes("la gare de Sousse")[0] == "railway station Sousse"
    assert g.variantes("gare routière de Sousse")[0] == "gare routière de Sousse"
    assert g.variantes("l'Ariana") == ["l'Ariana", "Ariana"]
    assert g.variantes("Garelle") == ["Garelle"]


def test_gare_ferroviaire_ignore_les_autres_objets(monkeypatch):
    simuler(monkeypatch, {"railway station Sousse": [
        brut("Gare routière", "amenity", "bus_station"), brut("Sousse", "railway", "station")]})
    assert [x.type for x in g.chercher("gare de Sousse")] == ["station"]


def test_panneaux_exclus_et_repli(monkeypatch):
    simuler(monkeypatch, {"gare de Sousse": [
        brut("Péage 1000m", "information", "guidepost"), brut("Gare", "amenity", "bus_station")]})
    assert [x.nom for x in g.chercher("gare de Sousse")] == ["Gare"]


def test_ambiguite_conservee_et_doublons_fusionnes(monkeypatch):
    simuler(monkeypatch, {"Sahloul": [brut("Sahloul"), brut("Sahloul", lat=35.00001),
                                      brut("Sahloul", lat=35.1)]})
    assert len(g.chercher("Sahloul")) == 2


def test_ville_avant_gouvernorat(monkeypatch):
    region = brut("Gouvernorat X", "boundary", "administrative") | {"addresstype": "state"}
    zone = brut("Délégation X", "boundary", "administrative") | {"addresstype": "state_district"}
    simuler(monkeypatch, {"X": [region, zone, brut("X")], "Y": [region],
                          "gouvernorat X": [region, brut("X")]})
    assert [x.nom for x in g.chercher("X")] == ["X", "Délégation X"]
    assert [x.nom for x in g.chercher("Y")] == ["Gouvernorat X"]  # rien de mieux
    assert g.chercher("gouvernorat X")[0].nom == "Gouvernorat X"


def test_cache(monkeypatch):
    appels = simuler(monkeypatch, {"Sfax": [brut("Sfax")]})
    assert g.chercher("Sfax") == g.chercher(" SFAX ")
    assert appels == ["Sfax"]


def test_cache_corrompu(monkeypatch):
    config.CACHE_GEOCODAGE.parent.mkdir()
    config.CACHE_GEOCODAGE.write_text("{oups")
    simuler(monkeypatch, {"Sfax": [brut("Sfax")]})
    assert g.chercher("Sfax")


@pytest.mark.parametrize("nom", ["Xyzville", "  "])
def test_introuvable(monkeypatch, nom):
    simuler(monkeypatch, {})
    with pytest.raises(LieuIntrouvable):
        g.chercher(nom)


def test_reseau_coupe(monkeypatch):
    def echec(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(requests, "get", echec)
    with pytest.raises(PasInternet):
        g.chercher("Sfax")


@pytest.mark.integration
def test_lieux_reels(monkeypatch):
    monkeypatch.setattr(g, "INTERVALLE", 1.1)
    gare = g.chercher("gare de Sousse")
    print(gare)
    assert gare[0].type in ("station", "halt") and abs(gare[0].lat - 35.83) < 0.03
    assert len(g.chercher("Sahloul")) >= 2
    tataouine = g.chercher("Tataouine")[0]
    assert abs(tataouine.lat - 32.93) < 0.05  # la ville, pas le gouvernorat (31,73)
    with pytest.raises(LieuIntrouvable):
        g.chercher("Zzqxville")
