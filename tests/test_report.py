"""Tests d'intégration de l'application Flask et du rejeu d'évaluation."""
import pytest

from app.app import create_app
from app.eval_runner import run_eval


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


def test_index_affiche_statut_et_dossiers(client):
    r = client.get("/")
    assert r.status_code == 200
    texte = r.get_data(as_text=True)
    assert "Démonstration technique" in texte
    assert "cas-avec-piece" in texte


def test_parcours_cas_avec_piece(client):
    r = client.post("/diagnostic", data={"dossier_id": "cas-avec-piece"})
    assert r.status_code == 302
    page = client.get(r.headers["Location"])
    assert page.status_code == 200
    texte = page.get_data(as_text=True)
    assert "Régularisation de solde" in texte
    assert "Somme de contrôle" in texte
    assert "OK ✓" in texte
    assert "ligne 3" in texte
    assert "fixture" in texte


def test_parcours_cas_sans_piece(client):
    r = client.post("/diagnostic", data={"dossier_id": "cas-sans-piece"})
    texte = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "Pièce à demander" in texte
    assert "inexplique" in texte
    assert "-15 000,00 €" in texte


def test_fiche_telechargeable_en_piece_jointe(client):
    r = client.post("/diagnostic", data={"dossier_id": "cas-regle-seule"})
    loc = r.headers["Location"]
    dl = client.get(loc + "/telecharger")
    assert dl.status_code == 200
    assert "attachment" in dl.headers.get("Content-Disposition", "")
    assert "fiche-" in dl.headers["Content-Disposition"]
    corps = dl.get_data(as_text=True)
    assert "<!doctype html>" in corps.lower()
    assert "Décomposition de l'écart" in corps


def test_fiche_inconnue_renvoie_404(client):
    assert client.get("/fiche/zzzz").status_code == 404


def test_saisie_manuelle(client):
    r = client.post("/diagnostic", data={
        "dossier_id": "",
        "source_a_nom": "Patrimoine", "date_a": "2026-10-31", "montant_a": "100000,00",
        "source_b_nom": "Investir", "date_b": "2026-11-15", "montant_b": "91500",
        "releve": "releve_mouvements.csv",
    })
    assert r.status_code == 302
    texte = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "mouvement" in texte
    assert "OK ✓" in texte


def test_saisie_invalide_renvoie_400(client):
    r = client.post("/diagnostic", data={
        "dossier_id": "",
        "date_a": "2026-10-31", "montant_a": "pas-un-nombre",
        "date_b": "2026-11-15", "montant_b": "91500",
    })
    assert r.status_code == 400


def test_page_eval(client):
    r = client.get("/eval")
    assert r.status_code == 200
    texte = r.get_data(as_text=True)
    assert "Taux d'écart correctement attribué" in texte
    assert "100.0" in texte


def test_metriques_eval_sur_jeu_fictif():
    m = run_eval(mode="fixture")
    assert m["dossiers"] == 3
    assert m["taux_attribution_correcte"] == 1.0
    assert all(d["somme_controle_ok"] for d in m["details"])
    assert m["modes_llm"] == {"regles_seules": 1, "fixture": 2}
    assert m["cout_total_usd"] > 0
