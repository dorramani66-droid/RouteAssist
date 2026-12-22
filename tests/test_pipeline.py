import pytest

from routeassist.comprehension import Demande
from routeassist.erreurs import DemandeIncomprise
from routeassist.pipeline import fusionner


def test_demande_complete_sans_preference_revient_a_rapide():
    assert fusionner(Demande("A", "B"), "X", "Y", "court") == Demande("A", "B", "rapide")


def test_demande_partielle_garde_le_formulaire():
    assert fusionner(Demande(None, "B"), "X", "Y", "court") == Demande("X", "B", "court")
    assert fusionner(Demande("A"), "", "", "rapide") == Demande("A", None, "rapide")


def test_hors_sujet():
    with pytest.raises(DemandeIncomprise):
        fusionner(Demande(), "X", "Y", "rapide")


@pytest.mark.parametrize("suite, attendu", [
    (Demande(preference="rapide"), Demande("X", "Y", "rapide")),
    (Demande("A"), Demande("A", "Y", "court")),
    (Demande(None, "B", "rapide"), Demande("X", "B", "rapide"))])
def test_suite_ne_change_que_ce_qui_est_dit(suite, attendu):
    assert fusionner(suite, "X", "Y", "court") == attendu
