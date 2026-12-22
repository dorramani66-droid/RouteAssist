"""Fonctions de mesure partagées par les scripts d'évaluation."""
import re
import unicodedata

_ARTICLES = {"le", "la", "les", "l", "un", "une", "de", "du", "des", "d", "a", "au", "aux"}


def mots(texte: str) -> list[str]:
    """Minuscules, sans accents ni ponctuation."""
    t = unicodedata.normalize("NFD", texte.lower().replace("œ", "oe"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9]+", t)


def erreurs_mots(reference: str, hypothese: str) -> tuple[int, int]:
    """Distance d'édition entre mots, et nombre de mots de la référence."""
    r, h = mots(reference), mots(hypothese)
    ligne = list(range(len(h) + 1))
    for i, a in enumerate(r, 1):
        precedent, ligne[0] = ligne[0], i
        for j, b in enumerate(h, 1):
            precedent, ligne[j] = ligne[j], min(ligne[j] + 1, ligne[j - 1] + 1,
                                               precedent + (a != b))
    return ligne[-1], len(r)


def wer(paires) -> float:
    """Taux d'erreur sur les mots, cumulé sur toutes les phrases."""
    couples = [erreurs_mots(r, h) for r, h in paires]
    return sum(e for e, _ in couples) / sum(n for _, n in couples)


def cle_lieu(lieu: str | None) -> str | None:
    """Forme comparable d'un lieu : « la gare de Sousse » et « gare Sousse » sont égales."""
    if not lieu:
        return None
    return "".join(m for m in mots(lieu) if m not in _ARTICLES)


def lieu_present(lieu: str, texte: str) -> bool:
    return cle_lieu(lieu) in (cle_lieu(texte) or "")
