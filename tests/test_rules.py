"""Tests du moteur de règles déterministes."""
from app.model import Valorisation, charger_dossiers, charger_releve
from app.rules import diagnostiquer, regle_comparaison_dates, somme_de_controle


def _dossier(id_dossier):
    return next(d for d in charger_dossiers() if d.id == id_dossier)


def test_regle_dates_differentes():
    d = _dossier("cas-avec-piece")
    c = regle_comparaison_dates(d.source_a, d.source_b)
    assert c is not None
    assert c.categorie == "dates"
    assert "15 jours" in c.libelle


def test_regle_dates_identiques_ne_signale_rien():
    d = _dossier("cas-regle-seule")
    a = d.source_a
    meme_date = Valorisation(a.source, a.date, a.montant_cents)
    assert regle_comparaison_dates(a, meme_date) is None


def test_cas_regle_seule_sans_llm():
    d = _dossier("cas-regle-seule")
    diag = diagnostiquer(d, charger_releve(d.releve), llm_mode="off")
    assert diag.attribution == ["mouvement"]
    assert diag.residuel_cents == 0
    assert diag.mode_llm == "regles_seules"
    assert diag.piece_a_demander is None
    assert diag.somme_controle_ok


def test_cas_avec_piece_via_fixture():
    d = _dossier("cas-avec-piece")
    diag = diagnostiquer(d, charger_releve(d.releve), llm_mode="fixture")
    assert diag.attribution == ["correction", "mouvement"]
    assert diag.residuel_cents == 0
    assert any(c.citation and "ligne 3" in c.citation for c in diag.composants)
    assert diag.mode_llm == "fixture"
    assert diag.cout_estime_usd > 0
    assert diag.somme_controle_ok


def test_cas_sans_piece_residuel_et_piece_a_demander():
    d = _dossier("cas-sans-piece")
    diag = diagnostiquer(d, charger_releve(d.releve), llm_mode="fixture")
    assert diag.attribution == ["inexplique", "mouvement"]
    assert diag.residuel_cents == -1500000
    assert diag.piece_a_demander is not None
    assert "Relevé historique" in diag.piece_a_demander
    assert diag.somme_controle_ok


def test_somme_de_controle_invariante_sur_tous_les_dossiers():
    for d in charger_dossiers():
        diag = diagnostiquer(d, charger_releve(d.releve), llm_mode="fixture")
        assert somme_de_controle(diag)
        assert sum(c.montant_cents for c in diag.composants) == diag.ecart_cents


def test_sans_releve_tout_reste_inexplique():
    d = _dossier("cas-avec-piece")
    diag = diagnostiquer(d, [], llm_mode="fixture")
    assert diag.attribution == ["inexplique"]
    assert diag.residuel_cents == diag.ecart_cents
    assert diag.somme_controle_ok
