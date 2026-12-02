"""Modèles de données et chargement des jeux fictifs embarqués.

Toutes les données de ce dépôt sont fictives (scénario inventé).
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
TOLERANCE_CENTS = 1  # 0,01 €


def eur_to_cents(valeur: str | float | int) -> int:
    """Convertit '182000.00', '182 000,00' ou 182000.0 en centimes (int)."""
    if isinstance(valeur, (int, float)):
        return int(round(float(valeur) * 100))
    texte = str(valeur).strip().replace(" ", " ").replace(" ", " ")
    texte = texte.replace(" ", "").replace(",", ".")
    return int(round(float(texte) * 100))


def cents_to_eur(cents: int) -> str:
    """Formate des centimes en '182 000,00 €' (format français)."""
    signe = "-" if cents < 0 else ""
    abs_c = abs(cents)
    return f"{signe}{abs_c // 100:,} €".replace(",", " ") + f",{abs_c % 100:02d}"


@dataclass
class Valorisation:
    source: str
    date: str  # ISO YYYY-MM-DD
    montant_cents: int


@dataclass
class LigneReleve:
    numero: int  # 1-based, rang dans le CSV (hors en-tête)
    date: str
    libelle: str
    nature: str  # mouvement | correction | autre
    montant_cents: int | None
    solde_cents: int | None


@dataclass
class Composant:
    categorie: str  # dates | mouvement | correction | inexplique
    libelle: str
    montant_cents: int
    citation: str | None = None


@dataclass
class Diagnostic:
    source_a: Valorisation
    source_b: Valorisation
    ecart_cents: int
    composants: list[Composant] = field(default_factory=list)
    residuel_cents: int = 0
    somme_controle_ok: bool = True
    piece_a_demander: str | None = None
    mode_llm: str = "regles_seules"  # regles_seules | fixture | api | off
    resume_llm: str = ""
    latence_ms: float = 0.0
    cout_estime_usd: float = 0.0
    tokens: dict = field(default_factory=dict)
    attribution: list[str] = field(default_factory=list)


@dataclass
class Dossier:
    id: str
    titre: str
    description: str
    source_a: Valorisation
    source_b: Valorisation
    releve: str | None
    attendu: dict


def charger_releve(nom: str) -> list[LigneReleve]:
    chemin = DATA_DIR / "releves" / nom
    lignes: list[LigneReleve] = []
    with chemin.open(newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f), start=1):
            lignes.append(LigneReleve(
                numero=i,
                date=row["date"].strip(),
                libelle=row["libelle"].strip(),
                nature=row["nature"].strip(),
                montant_cents=(eur_to_cents(row["montant"])
                               if row["montant"].strip() else None),
                solde_cents=(eur_to_cents(row["solde"])
                             if row["solde"].strip() else None),
            ))
    return lignes


def lister_releves() -> list[str]:
    return sorted(p.name for p in (DATA_DIR / "releves").glob("*.csv"))


def charger_dossiers() -> list[Dossier]:
    dossiers: list[Dossier] = []
    for p in sorted((DATA_DIR / "dossiers").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        dossiers.append(Dossier(
            id=d["id"],
            titre=d["titre"],
            description=d["description"],
            source_a=Valorisation(
                source=d["source_a"]["source"],
                date=d["source_a"]["date"],
                montant_cents=eur_to_cents(d["source_a"]["montant_eur"]),
            ),
            source_b=Valorisation(
                source=d["source_b"]["source"],
                date=d["source_b"]["date"],
                montant_cents=eur_to_cents(d["source_b"]["montant_eur"]),
            ),
            releve=d.get("releve"),
            attendu=d.get("attendu", {}),
        ))
    return dossiers
