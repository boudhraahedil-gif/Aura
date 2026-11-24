"""Tests déterministes des outils, sans modèle.   python -m pytest -q tests"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from outils import serveur  # noqa: E402


def test_total_et_calcul():
    t = serveur.total_par_produit("clavier")
    assert t.total == 2100 and t.calcul == "1200 + 900 = 2100"


def test_produit_inconnu_message_utile():
    with pytest.raises(ToolError, match="produits connus"):
        serveur.total_par_produit("claviers")


def test_note_hors_dossier_refusee(tmp_path, monkeypatch):
    monkeypatch.setattr(serveur, "SORTIE", tmp_path)
    with pytest.raises(ToolError):
        serveur.enregistrer_note("../evasion.txt", "x")
    assert serveur.enregistrer_note("bilan.md", "ok").octets == 2
