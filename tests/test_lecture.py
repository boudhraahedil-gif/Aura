"""Tests des trois verrous de la lecture seule (plan AURA, tâche 1.3).

    python -m pytest -q tests
"""
import sys
import time
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from outils import lecture  # noqa: E402

BASE = RACINE / "donnees" / "chinook.sqlite"


def test_select_simple():
    assert lecture.executer(BASE, "SELECT count(*) FROM Invoice").lignes == [[412]]


def test_with_select():
    r = lecture.executer(
        BASE, "WITH factures AS (SELECT InvoiceId FROM Invoice) SELECT count(*) FROM factures")
    assert r.lignes == [[412]]


def test_commentaire_apres_requete():
    r = lecture.executer(BASE, "SELECT count(*) FROM Invoice -- total des factures")
    assert r.lignes == [[412]]


@pytest.mark.parametrize("sql", [
    "DROP TABLE Invoice",
    "UPDATE Invoice SET Total = 0",
    "INSERT INTO Genre (Name) VALUES ('x')",
    "DELETE FROM Invoice",
    "ATTACH DATABASE 'x.db' AS p",
    "PRAGMA writable_schema = 1",
    "SELECT load_extension('x')",
    "SELECT 1; DROP TABLE Invoice",
])
def test_ecritures_refusees(sql):
    with pytest.raises(lecture.RefusLecture):
        lecture.executer(BASE, sql)


def test_attachement_ne_cree_aucun_fichier():
    with pytest.raises(lecture.RefusLecture):
        lecture.executer(BASE, "ATTACH DATABASE 'x.db' AS p")
    assert not (Path.cwd() / "x.db").exists()


def test_requete_recursive_interrompue():
    debut = time.monotonic()
    with pytest.raises(lecture.RefusLecture, match="interrupted"):
        lecture.executer(
            BASE,
            "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) "
            "SELECT count(*) FROM c")
    assert time.monotonic() - debut < 2.5


def test_troncature_a_deux_cents_lignes():
    r = lecture.executer(BASE, "SELECT Name FROM Track")
    assert len(r.lignes) == 200 and r.tronque is True


def test_valeurs_de_controle():
    r = lecture.executer(
        BASE,
        "SELECT count(*), (SELECT SUM(UnitPrice * Quantity) FROM InvoiceLine) FROM Invoice")
    factures, ca = r.lignes[0]
    assert factures == 412 and abs(ca - 2328.6) <= 0.01


def test_table_invoice_intacte_apres_les_refus():
    r = lecture.executer(BASE, "SELECT count(*) FROM Invoice")
    assert r.lignes == [[412]]
