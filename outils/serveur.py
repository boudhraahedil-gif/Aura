"""Serveur MCP du projet : les outils que l'agent peut appeler.

Règles :
- chaque outil a des entrées et une sortie typées (Pydantic) ;
- un échec prévu lève ToolError : son message est transmis au modèle, qui peut corriger l'appel ;
- les calculs, contrôles et règles métier sont faits ici, par le programme, jamais par le modèle ;
- chaque outil d'écriture a son niveau (A à D) et sa règle d'approbation dans opencode.json.

Les deux outils ci-dessous sont des exemples à remplacer par ceux du projet.
"""
import csv
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

RACINE = Path(__file__).resolve().parents[1]
DONNEES = RACINE / "donnees" / "ventes.csv"
SORTIE = RACINE / "sortie"

mcp = MCPServer("projet")


class Total(BaseModel):
    produit: str
    total: int = Field(description="somme des montants, calculée par le programme")
    lignes: int
    calcul: str = Field(description="le calcul exact, à citer dans la réponse")


class Note(BaseModel):
    fichier: str
    octets: int


def _ventes():
    with DONNEES.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@mcp.tool()
def total_par_produit(produit: str) -> Total:
    """Niveau A (lecture). Somme des ventes d'un produit, avec le calcul détaillé."""
    ventes = _ventes()
    connus = sorted({v["produit"] for v in ventes})
    if produit not in connus:
        raise ToolError(f"produit inconnu : {produit!r} ; produits connus : {connus}")
    montants = [int(v["montant"]) for v in ventes if v["produit"] == produit]
    return Total(produit=produit, total=sum(montants), lignes=len(montants),
                 calcul=" + ".join(map(str, montants)) + f" = {sum(montants)}")


@mcp.tool()
def enregistrer_note(nom: str, texte: str) -> Note:
    """Niveau C (écriture, soumise à approbation). Écrit une note dans sortie/."""
    SORTIE.mkdir(exist_ok=True)
    chemin = (SORTIE / nom).resolve()
    if not chemin.is_relative_to(SORTIE.resolve()) or not nom.endswith((".txt", ".md")):
        raise ToolError("nom refusé : un fichier .txt ou .md directement dans sortie/")
    chemin.write_text(texte, encoding="utf-8")
    return Note(fichier=f"sortie/{nom}", octets=len(texte.encode("utf-8")))


if __name__ == "__main__":
    mcp.run()
