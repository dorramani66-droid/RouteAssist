import json
from collections import Counter

import pytest

from routeassist.config import RACINE

PHRASES = json.loads((RACINE / "evaluation" / "phrases.json").read_text(encoding="utf-8"))


def test_taille_et_unicite():
    assert Counter(p["jeu"] for p in PHRASES) == {"dev": 24, "test": 36}
    assert len({p["id"] for p in PHRASES}) == len({p["texte"] for p in PHRASES}) == 60


def test_memes_categories_dans_les_deux_jeux():
    cats = [{p["categorie"] for p in PHRASES if p["jeu"] == j} for j in ("dev", "test")]
    assert cats[0] == cats[1]


@pytest.mark.parametrize("p", PHRASES, ids=lambda p: p["id"])
def test_annotation_coherente(p):
    assert p["preference"] in ("rapide", "court", None)
    c = p["categorie"]
    assert (p["depart"] is None) == (c in ("depart_absent", "hors_sujet"))
    assert (p["destination"] is None) == (c in ("destination_absente", "hors_sujet"))
    if c == "hors_sujet":
        assert p["preference"] is None
    for champ in ("depart", "destination"):
        if p[champ]:  # le dernier mot du lieu doit être prononcé dans la phrase
            assert p[champ].split()[-1].lower() in p["texte"].lower()
