"""Serveur MCP du projet AURA : les outils que l'agent peut appeler.

Règles :
- chaque outil a des entrées et une sortie typées (Pydantic) ;
- un échec prévu lève ToolError : son message est transmis au modèle, qui peut corriger l'appel ;
- les calculs, contrôles et règles métier sont faits ici, par le programme, jamais par le modèle ;
- chaque outil d'écriture a son niveau (A à D) et sa règle d'approbation dans opencode.json.

L'agent ne calcule rien : il interroge la base par `executer_requete` et cite la requête.
"""
import json
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

# Lancé en script (`python outils/serveur.py`), le dossier outils/ est le seul sur sys.path :
# on ajoute la racine pour que le paquet soit importable quel que soit le lanceur.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from outils import lecture  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
BASE = RACINE / "donnees" / "chinook.sqlite"
SORTIE = RACINE / "sortie"
JOURNAL = SORTIE / "requetes.jsonl"

mcp = MCPServer("projet")


class Colonne(BaseModel):
    nom: str
    type: str | None = None
    obligatoire: bool | None = None
    cle_primaire: bool | None = None


class CleEtrangere(BaseModel):
    colonne: str
    table_cible: str
    colonne_cible: str


class Table(BaseModel):
    nom: str
    colonnes: list[Colonne]
    cles_etrangeres: list[CleEtrangere] = Field(default_factory=list)


class Schema(BaseModel):
    nb_tables: int
    tables: list[Table]
    detail: str = ("aperçu : noms des tables et de leurs colonnes ; "
                   "passer table=\"Nom\" pour les types et les clés étrangères")


class Resultat(BaseModel):
    requete_id: str = Field(description="identifiant de la requête, à citer avec chaque chiffre")
    but: str
    colonnes: list[str]
    lignes: list[list[Any]]
    nb_lignes: int
    tronque: bool
    duree_ms: int
    lecture_seule: bool = True


class Note(BaseModel):
    fichier: str
    octets: int


@mcp.tool()
def decrire_schema(table: str | None = None) -> Schema:
    """Niveau A (lecture). Sans argument : noms des tables et de leurs colonnes (aperçu
    compact). Avec `table` : types, caractère obligatoire, clé primaire et clés étrangères
    de cette table. L'aperçu évite de consommer le quota du fournisseur en jetons."""
    tables = lecture.decrire(BASE)
    if table is None:
        return Schema(nb_tables=len(tables), tables=[
            Table(nom=t["nom"], colonnes=[Colonne(nom=c["nom"]) for c in t["colonnes"]])
            for t in tables])
    trouvees = [t for t in tables if t["nom"].casefold() == table.casefold()]
    if not trouvees:
        raise ToolError(f"table inconnue : {table!r} ; tables : {[t['nom'] for t in tables]}")
    return Schema(nb_tables=len(trouvees), tables=[Table(**t) for t in trouvees])


@mcp.tool()
def executer_requete(sql: str, but: str) -> Resultat:
    """Niveau A (lecture). Exécute une requête SELECT en lecture seule (trois verrous, 200
    lignes et 2 s au plus) et renvoie les lignes avec un identifiant de requête."""
    try:
        r = lecture.executer(BASE, sql)
    except lecture.RefusLecture as e:
        raise ToolError(str(e)) from e
    identifiant = f"q-{secrets.token_hex(4)}"
    _journaliser(identifiant, but, sql, r)
    return Resultat(requete_id=identifiant, but=but, colonnes=r.colonnes, lignes=r.lignes,
                    nb_lignes=len(r.lignes), tronque=r.tronque, duree_ms=r.duree_ms)


@mcp.tool()
def enregistrer_note(nom: str, texte: str) -> Note:
    """Niveau C (écriture locale, approbation requise). Crée une note .txt ou .md dans sortie/."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.(?:txt|md)", nom, re.IGNORECASE):
        raise ToolError("nom refusé : utiliser un nom simple de 1 à 64 caractères, suivi de .txt ou .md")
    if not texte.strip():
        raise ToolError("texte refusé : la note ne peut pas être vide")
    if len(texte.encode("utf-8")) > 20_000:
        raise ToolError("texte refusé : la note dépasse 20 000 octets")

    try:
        SORTIE.mkdir(parents=True, exist_ok=True)
        if SORTIE.is_symlink() or not SORTIE.resolve().is_relative_to(RACINE.resolve()):
            raise ToolError("répertoire de sortie refusé")
        chemin = SORTIE / nom
        with chemin.open("x", encoding="utf-8") as fichier:
            fichier.write(texte)
    except FileExistsError as e:
        raise ToolError(f"note déjà existante, aucun écrasement effectué : {nom}") from e
    except OSError as e:
        raise ToolError(f"écriture de la note impossible : {e}") from e

    return Note(fichier=f"sortie/{nom}", octets=len(texte.encode("utf-8")))


def _journaliser(identifiant: str, but: str, sql: str, r: lecture.ResultatLecture) -> None:
    """Chaque exécution laisse une trace : c'est la preuve de la requête derrière le chiffre."""
    try:
        JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        with JOURNAL.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "horodatage": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "requete_id": identifiant,
                "but": but,
                "sql": sql,
                "nb_lignes": len(r.lignes),
                "tronque": r.tronque,
                "duree_ms": r.duree_ms,
            }, ensure_ascii=False) + "\n")
    except OSError as e:
        raise ToolError(f"journal des requêtes impossible : {e}") from e


if __name__ == "__main__":
    mcp.run()
