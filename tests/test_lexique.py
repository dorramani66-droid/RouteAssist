import pytest

from routeassist import lexique as lx
from routeassist.comprehension import Demande


@pytest.mark.parametrize("entendu, attendu", [
    ("Saloul", "Sahloul"), ("Gerba", "Djerba"), ("la gare de Souce", "la gare de Sousse"),
    ("Tozer", "Tozeur"), ("Madia", "Mahdia")])
def test_corrige(entendu, attendu):
    assert lx.corriger_lieu(entendu) == attendu


@pytest.mark.parametrize("nom", ["Sousse", "Le Bardo", "l'Ariana", "Farhat Hached", "Zoo du Belvédère",
                                 "rue de Marseille", "aéroport de Tunis-Carthage", "BGA", "Paris", None])
def test_ne_touche_pas(nom):
    assert lx.corriger_lieu(nom) == nom


def test_demande_garde_la_preference():
    assert lx.corriger(Demande(None, "Gerba", "court")) == Demande(None, "Djerba", "court")


@pytest.mark.integration
def test_indices_tiennent_dans_la_limite_de_whisper():
    from routeassist import transcription as t
    modele = t.charger_modele("small")
    assert len(modele.hf_tokenizer.encode(t.CONTEXTE).ids) <= 224
