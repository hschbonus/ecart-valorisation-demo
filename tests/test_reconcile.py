"""Tests du rapprochement déterministe de montants."""
from app.model import LigneReleve, charger_releve
from app.reconcile import rapprocher_mouvements


def test_sous_ensemble_exact():
    lignes = charger_releve("releve_mouvements.csv")
    res = rapprocher_mouvements(-850000, lignes)
    assert sum(ligne.montant_cents for ligne in res) == -850000
    assert len(res) == 2


def test_ne_touche_pas_aux_lignes_correction():
    lignes = charger_releve("releve_apres.csv")
    res = rapprocher_mouvements(-1800000, lignes)
    assert [ligne.numero for ligne in res] == [2]
    assert all(ligne.nature == "mouvement" for ligne in res)


def test_ecart_nul_ne_rapproche_rien():
    assert rapprocher_mouvements(0, charger_releve("releve_mouvements.csv")) == []


def test_signe_oppose_rejete():
    lignes = [LigneReleve(1, "2026-11-01", "Versement reçu", "mouvement", 50000, None)]
    assert rapprocher_mouvements(-10000, lignes) == []


def test_montant_superieur_a_lecart_rejete():
    lignes = [LigneReleve(1, "2026-11-01", "Gros retrait", "mouvement", -9000000, None)]
    assert rapprocher_mouvements(-10000, lignes) == []


def test_meilleure_explication_partielle():
    lignes = [
        LigneReleve(1, "2026-11-01", "Petit", "mouvement", -300000, None),
        LigneReleve(2, "2026-11-02", "Gros", "mouvement", -700000, None),
    ]
    res = rapprocher_mouvements(-800000, lignes)
    assert [ligne.numero for ligne in res] == [2]
    assert sum(ligne.montant_cents for ligne in res) == -700000
