"""Rapprochement déterministe des montants (subset-sum exact en centimes)."""
from __future__ import annotations

from .model import LigneReleve


def rapprocher_mouvements(ecart_cents: int, lignes: list[LigneReleve]) -> list[LigneReleve]:
    """Sous-ensemble de lignes `mouvement` expliquant le mieux l'écart.

    On cherche une somme s de même signe que l'écart, |s| <= |ecart|, qui minimise
    |ecart - s|. Égalité : sous-ensemble le plus petit, puis rangs les plus bas.
    Force brute bornée (2^n pour n <= 20 lignes de mouvement) : suffisant pour un
    relevé d'exemple ; au-delà, repli glouton déterministe.
    """
    candidats = [ligne for ligne in lignes if ligne.nature == "mouvement" and ligne.montant_cents]
    if ecart_cents == 0 or not candidats:
        return []
    if len(candidats) > 20:
        return _glouton(ecart_cents, candidats)
    meilleur: tuple | None = None  # ((distance, taille, indices), indices)
    n = len(candidats)
    for masque in range(1, 1 << n):
        indices = [i for i in range(n) if (masque >> i) & 1]
        somme = sum(candidats[i].montant_cents for i in indices)
        if somme == 0 or (somme > 0) != (ecart_cents > 0) or abs(somme) > abs(ecart_cents):
            continue
        cle = (abs(ecart_cents - somme), len(indices), indices)
        if meilleur is None or cle < meilleur[0]:
            meilleur = (cle, indices)
    if meilleur is None:
        return []
    return [candidats[i] for i in meilleur[1]]


def _glouton(ecart_cents: int, candidats: list[LigneReleve]) -> list[LigneReleve]:
    """Repli déterministe au-delà de 20 lignes : plus gros montants d'abord."""
    meilleur = (abs(ecart_cents), 0, [])
    courant, indices = 0, []
    ordre = sorted(enumerate(candidats), key=lambda t: -abs(t[1].montant_cents or 0))
    for i, ligne in ordre:
        m = ligne.montant_cents or 0
        if m == 0:
            continue
        nouveau = courant + m
        if (nouveau > 0) == (ecart_cents > 0) and abs(nouveau) <= abs(ecart_cents):
            courant, indices = nouveau, indices + [i]
            if abs(ecart_cents - courant) < meilleur[0]:
                meilleur = (abs(ecart_cents - courant), courant, list(indices))
    return [candidats[i] for i in meilleur[2]]
