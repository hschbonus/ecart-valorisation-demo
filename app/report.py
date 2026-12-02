"""Registre en mémoire des fiches produites (pas de persistance : perdu à l'arrêt du serveur)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .model import Diagnostic, Dossier, LigneReleve

REPORTS: dict[str, dict] = {}


def enregistrer(dossier: Dossier, diag: Diagnostic,
                lignes: list[LigneReleve]) -> str:
    token = uuid.uuid4().hex[:12]
    REPORTS[token] = {
        "token": token,
        "dossier": dossier,
        "diag": diag,
        "lignes": lignes,
        "genere_le": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    return token


def recuperer(token: str) -> dict | None:
    return REPORTS.get(token)
