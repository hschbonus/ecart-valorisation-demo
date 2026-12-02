"""Rejeu des dossiers fictifs embarqués et métriques de fiabilité.

Usage CLI : python -m app.eval_runner
"""
from __future__ import annotations

import json
import os

from .model import TOLERANCE_CENTS, charger_dossiers, charger_releve, eur_to_cents
from .rules import diagnostiquer


def run_eval(mode: str = "auto") -> dict:
    dossiers = charger_dossiers()
    details = []
    for d in dossiers:
        lignes = charger_releve(d.releve) if d.releve else []
        diag = diagnostiquer(d, lignes, llm_mode=mode)
        attendu = d.attendu
        attribution_ok = sorted(diag.attribution) == sorted(attendu.get("attribution", []))
        residu_attendu = eur_to_cents(attendu.get("residu_eur", 0.0))
        residu_ok = abs(diag.residuel_cents - residu_attendu) <= TOLERANCE_CENTS
        if attendu.get("piece"):
            piece_ok = diag.piece_a_demander is not None
        else:
            piece_ok = diag.piece_a_demander is None
        details.append({
            "dossier": d.id,
            "titre": d.titre,
            "attribution": diag.attribution,
            "attribution_attendue": attendu.get("attribution", []),
            "residuel_eur": diag.residuel_cents / 100,
            "somme_controle_ok": diag.somme_controle_ok,
            "piece_a_demander": diag.piece_a_demander,
            "mode_llm": diag.mode_llm,
            "latence_ms": round(diag.latence_ms, 2),
            "cout_estime_usd": round(diag.cout_estime_usd, 6),
            "ok": attribution_ok and residu_ok and piece_ok and diag.somme_controle_ok,
        })
    n = len(details)
    correct = sum(1 for d in details if d["ok"])
    latences = [d["latence_ms"] for d in details]
    couts = [d["cout_estime_usd"] for d in details]
    modes: dict[str, int] = {}
    for d in details:
        modes[d["mode_llm"]] = modes.get(d["mode_llm"], 0) + 1
    return {
        "dossiers": n,
        "taux_attribution_correcte": correct / n if n else 0.0,
        "latence_ms_moyenne": round(sum(latences) / n, 2) if n else 0.0,
        "cout_total_usd": round(sum(couts), 6),
        "cout_moyen_usd_par_dossier": round(sum(couts) / n, 6) if n else 0.0,
        "modes_llm": modes,
        "details": details,
    }


def main() -> None:
    mode = os.environ.get("LLM_MODE", "auto")
    print(json.dumps(run_eval(mode=mode), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
