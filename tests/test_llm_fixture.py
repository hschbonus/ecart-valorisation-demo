"""Tests du repli fixture et de la validation des citations LLM."""
from app.llm import extraire_corrections
from app.model import charger_releve


def test_fixture_trouve_la_citation():
    lignes = charger_releve("releve_apres.csv")
    r = extraire_corrections(-1500000, lignes, exclus={2}, mode="fixture")
    assert r.mode == "fixture"
    assert len(r.citations) == 1
    assert r.citations[0].numero == 3
    assert r.citations[0].montant_cents == -1500000
    assert r.cout_usd > 0
    assert r.tokens == {"input": 512, "output": 118}


def test_fixture_citation_invalide_sur_releve_incomplet():
    # releve_avant.csv n'a que 2 lignes : la ligne 3 citée par la fixture n'existe pas.
    lignes = charger_releve("releve_avant.csv")
    r = extraire_corrections(-1500000, lignes, exclus={2}, mode="fixture")
    assert r.citations == []


def test_mode_off_ne_fait_aucun_appel():
    r = extraire_corrections(-1500000, charger_releve("releve_apres.csv"),
                             exclus=set(), mode="off")
    assert r.mode == "off"
    assert r.citations == []
    assert r.cout_usd == 0.0


def test_fixture_residuel_inconnu():
    r = extraire_corrections(-123456, charger_releve("releve_apres.csv"),
                             exclus=set(), mode="fixture")
    assert r.citations == []


def test_citation_avec_mauvais_montant_rejetee():
    from app.llm import _valider
    lignes = charger_releve("releve_apres.csv")
    brutes = [{"ligne": 3, "montant": -14000.0}]  # montant qui ne colle pas au CSV
    assert _valider(brutes, lignes, exclus=set()) == []
