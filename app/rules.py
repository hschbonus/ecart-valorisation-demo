"""Moteur de règles déterministes pour le diagnostic d'écart de valorisation.

Pipeline : règle des dates -> rapprochement de mouvements -> somme de contrôle.
Si un résidu persiste, appel LLM optionnel (avec validation des citations).
"""
from __future__ import annotations

import time
from datetime import date

from .llm import extraire_corrections
from .model import Composant, Diagnostic, Dossier, LigneReleve, TOLERANCE_CENTS
from .reconcile import rapprocher_mouvements


def regle_comparaison_dates(a, b) -> Composant | None:
    """Règle 1 : signale une comparaison entre deux dates différentes."""
    if a.date == b.date:
        return None
    jours = abs((date.fromisoformat(b.date) - date.fromisoformat(a.date)).days)
    return Composant(
        categorie="dates",
        libelle=(f"Comparaison à dates différentes : {a.source} au {a.date} vs "
                 f"{b.source} au {b.date} ({jours} jours d'écart)."),
        montant_cents=0,
    )


def somme_de_controle(diag: Diagnostic) -> bool:
    """Règle 3 : la somme des composantes doit redonner exactement l'écart."""
    total = sum(c.montant_cents for c in diag.composants)
    return abs(total - diag.ecart_cents) <= TOLERANCE_CENTS


def diagnostiquer(dossier: Dossier, lignes: list[LigneReleve], llm_mode: str = "auto",
                  api_key: str | None = None) -> Diagnostic:
    t0 = time.perf_counter()
    a, b = dossier.source_a, dossier.source_b
    ecart = b.montant_cents - a.montant_cents
    diag = Diagnostic(source_a=a, source_b=b, ecart_cents=ecart)

    comp_dates = regle_comparaison_dates(a, b)
    if comp_dates is not None:
        diag.composants.append(comp_dates)

    mouvements = rapprocher_mouvements(ecart, lignes)
    utilises: set[int] = set()
    part_mouvements = 0
    for ligne in mouvements:
        utilises.add(ligne.numero)
        part_mouvements += ligne.montant_cents
        diag.composants.append(Composant(
            categorie="mouvement",
            libelle=f"{ligne.date} — {ligne.libelle}",
            montant_cents=ligne.montant_cents,
            citation=f"ligne {ligne.numero} du relevé",
        ))

    residuel = ecart - part_mouvements
    if abs(residuel) > TOLERANCE_CENTS and lignes:
        res_llm = extraire_corrections(residuel, lignes, utilises,
                                       mode=llm_mode, api_key=api_key)
        for cit in res_llm.citations:
            residuel -= cit.montant_cents
            diag.composants.append(Composant(
                categorie="correction",
                libelle=cit.libelle,
                montant_cents=cit.montant_cents,
                citation=(f"ligne {cit.numero} du relevé, citée par le modèle "
                          f"(mode {res_llm.mode})"),
            ))
        diag.mode_llm = res_llm.mode
        diag.resume_llm = res_llm.resume
        diag.tokens = res_llm.tokens
        diag.cout_estime_usd = res_llm.cout_usd

    if abs(residuel) > TOLERANCE_CENTS:
        diag.composants.append(Composant(
            categorie="inexplique",
            libelle="Part non expliquée ni par les règles ni par le relevé fourni",
            montant_cents=residuel,
        ))
        diag.piece_a_demander = (f"Relevé historique du compte entre le {a.date} "
                                 f"et le {b.date} (source {b.source})")

    diag.residuel_cents = residuel
    diag.somme_controle_ok = somme_de_controle(diag)
    diag.attribution = sorted({c.categorie for c in diag.composants
                               if c.categorie != "dates"})
    diag.latence_ms = (time.perf_counter() - t0) * 1000
    return diag
