"""Contrôles déterministes de l'espace de travail, à lancer avant chaque commit.

    python checks/verifier.py

1. les tests des outils passent ;
2. opencode.json est valide et l'agent principal refuse par défaut ;
3. chaque outil d'écriture du serveur (niveau B, C ou D dans sa docstring) a une règle dans opencode.json ;
4. aucune clé dans les fichiers suivis par git.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
erreurs = []

if subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=RACINE).returncode != 0:
    erreurs.append("tests des outils en échec")

config = json.loads((RACINE / "opencode.json").read_text(encoding="utf-8"))
agent = config["agents"][config["default_agent"]]
regles = agent.get("permissions", [])
if not regles or regles[0] != {"action": "*", "resource": "*", "effect": "deny"}:
    erreurs.append("l'agent principal doit commencer par refuser tout (action *, deny)")

serveur = ast.parse((RACINE / "outils" / "serveur.py").read_text(encoding="utf-8"))
for f in serveur.body:
    if isinstance(f, ast.FunctionDef) and any("tool" in ast.unparse(d) for d in f.decorator_list):
        doc = ast.get_docstring(f) or ""
        niveau = re.search(r"Niveau ([ABCD])", doc)
        if not niveau:
            erreurs.append(f"outil {f.name} : niveau A–D absent de la docstring")
            continue
        action = f"projet_{f.name}"
        effet = next((r["effect"] for r in reversed(regles) if r["action"] in (action, "projet_*", "*")), None)
        if niveau.group(1) in "BCD" and effet != "ask" and effet != "deny":
            erreurs.append(f"outil {f.name} (niveau {niveau.group(1)}) : effet « {effet} », il faut ask ou deny")

suivis = subprocess.run(["git", "ls-files"], cwd=RACINE, capture_output=True, text=True).stdout.split()
for nom in suivis:
    chemin = RACINE / nom
    if chemin.is_file() and re.search(rb"gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}", chemin.read_bytes()):
        erreurs.append(f"clé possible dans {nom}")

print("\n".join(erreurs) or "contrôles : aucun problème")
sys.exit(1 if erreurs else 0)
