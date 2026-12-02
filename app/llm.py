"""Extraction LLM optionnelle, avec repli déterministe sur fixture enregistrée.

Sans ANTHROPIC_API_KEY (mode par défaut) : `fixture`, l'application fonctionne hors ligne.
Toute citation renvoyée par le modèle est re-validée contre le CSV réellement fourni
(numéro de ligne + montant), ce qui fait échouer proprement les citations fantômes.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from .model import DATA_DIR, LigneReleve, TOLERANCE_CENTS, cents_to_eur

FIXTURE_PATH = DATA_DIR / "fixtures" / "reponse_llm.json"
MODELE = "claude-sonnet-4-20250514"
# Hypothèse de prix affichée (USD par million de tokens) — à ajuster selon le modèle.
PRIX_USD_PAR_MTOKEN = {"input": 3.0, "output": 15.0}


@dataclass
class Citation:
    numero: int
    libelle: str
    montant_cents: int


@dataclass
class ResultatLLM:
    mode: str  # fixture | api | off
    citations: list[Citation] = field(default_factory=list)
    resume: str = ""
    tokens: dict = field(default_factory=dict)
    cout_usd: float = 0.0


def cout_usd(tokens: dict) -> float:
    return (tokens.get("input", 0) / 1_000_000 * PRIX_USD_PAR_MTOKEN["input"]
            + tokens.get("output", 0) / 1_000_000 * PRIX_USD_PAR_MTOKEN["output"])


def _valider(citations_brutes: list[dict], lignes: list[LigneReleve],
             exclus: set[int]) -> list[Citation]:
    par_numero = {ligne.numero: ligne for ligne in lignes}
    retenues: list[Citation] = []
    for c in citations_brutes:
        try:
            ligne = par_numero.get(int(c.get("ligne", -1)))
        except (TypeError, ValueError):
            continue
        if ligne is None or ligne.numero in exclus or ligne.montant_cents is None:
            continue
        try:
            montant = int(round(float(c.get("montant", 0)) * 100))
        except (TypeError, ValueError):
            continue
        if abs(ligne.montant_cents - montant) > TOLERANCE_CENTS:
            continue
        retenues.append(Citation(ligne.numero, ligne.libelle, ligne.montant_cents))
    return retenues


def _fixture(residuel_cents: int, lignes: list[LigneReleve],
             exclus: set[int]) -> ResultatLLM:
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    for ex in data.get("exemples", []):
        if abs(int(round(ex["residuel_eur"] * 100)) - residuel_cents) <= TOLERANCE_CENTS:
            citations = _valider(ex.get("citations", []), lignes, exclus)
            tokens = ex.get("tokens", {})
            resume = ex.get("resume", "")
            if not citations:
                resume = ("Aucune ligne du relevé fourni ne valide la citation "
                          "enregistrée. " + resume)
            return ResultatLLM(mode="fixture", citations=citations, resume=resume,
                               tokens=tokens, cout_usd=cout_usd(tokens))
    return ResultatLLM(mode="fixture",
                       resume="Aucun exemple de fixture pour ce résiduel.")


def _prompt(residuel_cents: int, lignes: list[LigneReleve]) -> str:
    releve = "\n".join(
        f"ligne {ligne.numero} | {ligne.date} | {ligne.libelle} | {ligne.nature} | "
        + (cents_to_eur(ligne.montant_cents) if ligne.montant_cents is not None else "-")
        for ligne in lignes
    )
    return (
        f"Un écart résiduel de {cents_to_eur(residuel_cents)} reste inexpliqué après "
        "les règles déterministes. Voici le relevé bancaire (fictif) :\n\n"
        f"{releve}\n\n"
        "Extrais les lignes du relevé qui expliquent ce résiduel (correction de "
        "données, régularisation, etc.). Réponds UNIQUEMENT en JSON valide :\n"
        '{"citations": [{"ligne": <numéro>, "montant": <montant en euros>}], '
        '"resume": "<phrase citant les lignes>"}'
    )


def _appel_api(residuel_cents: int, lignes: list[LigneReleve], exclus: set[int],
               api_key: str) -> ResultatLLM:
    import anthropic  # import tardif : dépendance optionnelle à l'exécution

    client = anthropic.Anthropic(api_key=api_key)
    reponse = client.messages.create(
        model=MODELE,
        max_tokens=512,
        system="Tu es un analyste financier. Tu réponds uniquement en JSON valide.",
        messages=[{"role": "user", "content": _prompt(residuel_cents, lignes)}],
    )
    texte = reponse.content[0].text.strip()
    texte = re.sub(r"^```(?:json)?|```$", "", texte, flags=re.MULTILINE).strip()
    data = json.loads(texte)
    tokens = {"input": reponse.usage.input_tokens, "output": reponse.usage.output_tokens}
    return ResultatLLM(
        mode="api",
        citations=_valider(data.get("citations", []), lignes, exclus),
        resume=data.get("resume", ""),
        tokens=tokens,
        cout_usd=cout_usd(tokens),
    )


def extraire_corrections(residuel_cents: int, lignes: list[LigneReleve],
                         exclus: set[int], mode: str = "auto",
                         api_key: str | None = None) -> ResultatLLM:
    """Extrait les lignes du relevé expliquant le résidu.

    mode : auto (API si clé présente, sinon fixture) | api | fixture | off.
    """
    if mode == "off":
        return ResultatLLM(mode="off", resume="Appel LLM désactivé (LLM_MODE=off).")
    if mode == "fixture":
        return _fixture(residuel_cents, lignes, exclus)
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if mode == "api" or (mode == "auto" and key):
        if not key:
            return ResultatLLM(mode="off",
                               resume="LLM_MODE=api mais aucune clé fournie.")
        try:
            return _appel_api(residuel_cents, lignes, exclus, key)
        except Exception as exc:  # repli de sécurité sur la fixture
            fixture = _fixture(residuel_cents, lignes, exclus)
            fixture.resume = (f"Appel API en échec ({exc.__class__.__name__}) ; "
                              "repli sur la fixture. " + fixture.resume)
            return fixture
    return _fixture(residuel_cents, lignes, exclus)
