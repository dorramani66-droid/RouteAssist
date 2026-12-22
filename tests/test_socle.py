import inspect

from routeassist import config, erreurs


def test_valeur_vide_utilise_le_defaut(monkeypatch):
    monkeypatch.setenv("X_TEST", "  ")
    assert config._lire("X_TEST", "defaut") == "defaut"
    monkeypatch.setenv("X_TEST", "autre")
    assert config._lire("X_TEST", "defaut") == "autre"


def test_messages_lisibles():
    for _, c in inspect.getmembers(erreurs, inspect.isclass):
        e = c("Zarzis") if c is erreurs.LieuIntrouvable else c()
        assert isinstance(e, erreurs.ErreurRouteAssist) and len(str(e)) > 15
    assert "Zarzis" in str(erreurs.LieuIntrouvable("Zarzis"))
