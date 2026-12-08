import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from evals import evaluer  # noqa: E402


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
    journal.write_text('{"requete_id":"q-existante"}\n', encoding="utf-8")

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
    assert journal.read_text(encoding="utf-8") == '{"requete_id":"q-existante"}\n'
