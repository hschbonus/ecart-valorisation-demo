"""Application Flask — diagnostic d'écart de valorisation (données d'exemple 100 % fictives)."""
from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, Response, redirect, render_template, request, url_for

from .eval_runner import run_eval
from .model import (Dossier, Valorisation, cents_to_eur, charger_dossiers,
                    charger_releve, eur_to_cents, lister_releves)
from .report import enregistrer, recuperer
from .rules import diagnostiquer

CSS_PATH = Path(__file__).parent / "static" / "style.css"


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "demo-fictive")

    @app.template_filter("eur")
    def fmt_eur(cents: int) -> str:
        return cents_to_eur(cents)

    @app.route("/health")
    def health():
        return {"status": "ok"}

    @app.route("/")
    def index():
        return render_template("index.html", dossiers=charger_dossiers(),
                               releves=lister_releves())

    @app.route("/diagnostic", methods=["POST"])
    def diagnostic():
        dossier_id = request.form.get("dossier_id", "")
        releve_nom = request.form.get("releve") or None
        if dossier_id:
            dossier = next((d for d in charger_dossiers() if d.id == dossier_id), None)
            if dossier is None:
                return "Dossier inconnu", 400
            if not releve_nom:
                releve_nom = dossier.releve
        else:
            try:
                dossier = Dossier(
                    id="saisie-manuelle",
                    titre="Saisie manuelle",
                    description="Diagnostic saisi depuis le formulaire.",
                    source_a=Valorisation(
                        source=request.form.get("source_a_nom") or "Source A",
                        date=request.form["date_a"],
                        montant_cents=eur_to_cents(request.form["montant_a"]),
                    ),
                    source_b=Valorisation(
                        source=request.form.get("source_b_nom") or "Source B",
                        date=request.form["date_b"],
                        montant_cents=eur_to_cents(request.form["montant_b"]),
                    ),
                    releve=releve_nom,
                    attendu={},
                )
            except (KeyError, ValueError):
                return "Saisie invalide (dates ISO AAAA-MM-JJ, montants en euros).", 400
        lignes = charger_releve(releve_nom) if releve_nom else []
        mode = os.environ.get("LLM_MODE", "auto")
        diag = diagnostiquer(dossier, lignes, llm_mode=mode)
        token = enregistrer(dossier, diag, lignes)
        return redirect(url_for("fiche", token=token))

    @app.route("/fiche/<token>")
    def fiche(token):
        r = recuperer(token)
        if r is None:
            return "Fiche inconnue ou expirée (registre en mémoire).", 404
        return render_template("fiche.html", **r)

    @app.route("/fiche/<token>/telecharger")
    def telecharger(token):
        r = recuperer(token)
        if r is None:
            return "Fiche inconnue ou expirée (registre en mémoire).", 404
        html = render_template("fiche_standalone.html",
                               css=CSS_PATH.read_text(encoding="utf-8"), **r)
        return Response(
            html,
            mimetype="text/html",
            headers={"Content-Disposition": f"attachment; filename=fiche-{token}.html"},
        )

    @app.route("/eval")
    def eval_page():
        mode = os.environ.get("EVAL_LLM_MODE", "auto")
        return render_template("eval.html", metrics=run_eval(mode=mode))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
