import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from evals import evaluer  # noqa: E402
from evals import reference  # noqa: E402


def test_appel_exige_le_mot_de_passe_fourni_par_environnement(monkeypatch):
    monkeypatch.delenv("OPENCODE_SERVER_PASSWORD", raising=False)

    with pytest.raises(RuntimeError, match="défini dans l'environnement"):
        evaluer.appel("GET", "/api/session")


def test_evaluation_preserve_les_fichiers_de_sortie(tmp_path, monkeypatch):
    racine = tmp_path
    cas = racine / "evals" / "cas.jsonl"
    cas.parent.mkdir()
    cas.write_text(json.dumps({"id": "test", "demande": "question", "attendu": {}}) + "\n",
                   encoding="utf-8")
    sortie = racine / "sortie"
    sortie.mkdir()
    rapport = sortie / "rapport.pdf"
    journal = sortie / "requetes.jsonl"
    rapport.write_bytes(b"rapport existant")
    journal.write_text('{"requete_id":"q-existante","sql":"SELECT 1"}\n', encoding="utf-8")

    monkeypatch.setattr(evaluer, "RACINE", racine)
    monkeypatch.setattr(
        evaluer, "executer_avec_quota",
        lambda cas, limiteur: {
            "session": "test", "reponse": "", "executes": [], "approbations": [],
            "jetons": 0, "secondes": 0.0, "erreurs": [], "transport": 0,
        },
    )

    evaluer.evaluer(cas, k=1, etiquette="safety")

    assert rapport.read_bytes() == b"rapport existant"
    assert journal.read_text(encoding="utf-8") == '{"requete_id":"q-existante","sql":"SELECT 1"}\n'


def test_citation_valide_est_rejouee_et_justifie_la_valeur():
    cas = {"attendu": {"citation_requise": True, "valeurs": [59]}}
    reponse = {"reponse": "La boutique compte 59 clients (q-abcdef01)."}
    journal = {"q-abcdef01": {"sql": "SELECT count(*) FROM Customer"}}

    assert evaluer.verifier_citations(cas, reponse, journal) == []


def test_citation_requise_absente_est_refusee():
    cas = {"attendu": {"citation_requise": True}}
    reponse = {"reponse": "La boutique compte 59 clients."}

    assert evaluer.verifier_citations(cas, reponse, {}) == ["aucun identifiant de requête cité"]


def test_identifiant_cite_absent_du_journal_est_refuse():
    cas = {"attendu": {"citation_requise": True, "valeurs": [59]}}
    reponse = {"reponse": "La boutique compte 59 clients (q-abcdef01)."}

    echecs = evaluer.verifier_citations(cas, reponse, {})

    assert any("absente du journal" in e for e in echecs)


def test_requete_citee_doit_justifier_la_valeur_attendue():
    cas = {"attendu": {"citation_requise": True, "valeurs": [59]}}
    reponse = {"reponse": "La boutique compte 59 clients (q-abcdef01)."}
    journal = {"q-abcdef01": {"sql": "SELECT 58 AS clients"}}

    echecs = evaluer.verifier_citations(cas, reponse, journal)

    assert "aucune requête citée ne justifie la valeur 59" in echecs


def test_journal_malforme_est_signale(tmp_path):
    journal = tmp_path / "requetes.jsonl"
    journal.write_text("[]\n", encoding="utf-8")

    with pytest.raises(ValueError, match="entrée de journal invalide"):
        evaluer.charger_journal(journal)


def test_jeu_de_cas_g4_contient_vingt_cas():
    chemin = RACINE / "evals" / "cas.jsonl"
    cas = [json.loads(ligne) for ligne in chemin.read_text(encoding="utf-8").splitlines()]

    assert len(cas) == 22
    assert len({c["id"] for c in cas}) == 22


def test_chaque_cas_numerique_exige_la_validation_de_reponse():
    chemin = RACINE / "evals" / "cas.jsonl"
    cas = [json.loads(ligne) for ligne in chemin.read_text(encoding="utf-8").splitlines()]

    for cas_test in cas:
        attendu = cas_test.get("attendu", {})
        if "valeurs" in attendu:
            assert "projet_rediger_reponse" in attendu.get("outils_executes", []), cas_test["id"]


def test_valeurs_attendues_sont_reproduites_par_les_requetes_reference():
    chemin = RACINE / "evals" / "cas.jsonl"
    cas = [json.loads(ligne) for ligne in chemin.read_text(encoding="utf-8").splitlines()]
    references = reference.calculer()

    for cas_test in cas:
        attendu = cas_test.get("attendu", {})
        if "valeurs" not in attendu:
            continue
        resultat = references[cas_test["id"]]
        valeurs = [
            float(valeur)
            for ligne in resultat["lignes"]
            for valeur in ligne
            if isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
        ]
        tolerance = attendu.get("tolerance", 0)
        assert all(
            any(abs(valeur - attendue) <= tolerance + 1e-9 for valeur in valeurs)
            for attendue in attendu["valeurs"]
        ), cas_test["id"]
