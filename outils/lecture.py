"""Lecture seule de la base Chinook : trois verrous indépendants.

1. `verifier_sql` n'admet qu'une instruction SELECT (ou WITH/UNION/INTERSECT/EXCEPT) ;
2. la connexion est ouverte en `mode=ro`, SQLite refuse alors toute écriture ;
3. `autoriser` est un gardien consulté par SQLite avant chaque opération : seules les
   lectures passent, les fonctions dangereuses sont refusées nommément.

Si l'un cède, les deux autres tiennent. Aucune de ces règles ne dépend du modèle.
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

import sqlglot
from sqlglot import exp

LIRE = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}
INTERDITES = {"load_extension", "readfile", "writefile"}
RACINES_ADMISES = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class RefusLecture(ValueError):
    """Requête refusée par l'un des verrous ; le message dit lequel et pourquoi."""


def verifier_sql(sql: str) -> None:
    """Verrou 1 : une seule instruction, et c'est une lecture."""
    try:
        arbres = [a for a in sqlglot.parse(sql, read="sqlite") if a is not None]
    except sqlglot.errors.ParseError as e:
        raise RefusLecture(f"requête SQL illisible : {e}") from e
    if len(arbres) != 1:
        raise RefusLecture("une seule instruction SQL est admise")
    if not isinstance(arbres[0], RACINES_ADMISES):
        raise RefusLecture(
            f"seules les requêtes SELECT sont admises (reçu : {type(arbres[0]).__name__})"
        )


def autoriser(action, arg1, arg2, base, declencheur):
    """Verrou 3 : le gardien SQLite ; tout ce qui n'est pas une lecture est refusé."""
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in INTERDITES:
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK if action in LIRE else sqlite3.SQLITE_DENY


@dataclass
class ResultatLecture:
    colonnes: list[str]
    lignes: list[list]
    tronque: bool
    duree_ms: int

    @property
    def valeurs(self) -> list:
        return [c for ligne in self.lignes for c in ligne]


def executer(chemin, sql: str, max_lignes: int = 200, delai_s: float = 2.0) -> ResultatLecture:
    """Exécute une lecture sous les trois verrous, avec plafond de lignes et de durée."""
    chemin = Path(chemin)
    if not chemin.is_file():
        raise RefusLecture(f"base introuvable : {chemin}")
    verifier_sql(sql)
    debut = time.monotonic()
    fin = debut + delai_s
    # Verrou 2 : ouverture en lecture seule, même si le gardien était contourné.
    con = sqlite3.connect(f"file:{chemin}?mode=ro", uri=True)
    con.set_authorizer(autoriser)
    con.set_progress_handler(lambda: 1 if time.monotonic() > fin else 0, 10_000)
    try:
        cur = con.execute(sql)
        lignes = cur.fetchmany(max_lignes + 1)
        colonnes = [d[0] for d in cur.description]
    except sqlite3.DatabaseError as e:
        raise RefusLecture(f"requête refusée par SQLite : {e}") from e
    finally:
        con.close()
    duree_ms = int((time.monotonic() - debut) * 1000)
    return ResultatLecture(
        colonnes=colonnes,
        lignes=[[_jsonable(c) for c in ligne] for ligne in lignes[:max_lignes]],
        tronque=len(lignes) > max_lignes,
        duree_ms=duree_ms,
    )


def decrire(chemin) -> list[dict]:
    """Schéma de la base, lu par PRAGMA sur une connexion en lecture seule dédiée.

    Cette connexion n'a pas de gardien : PRAGMA n'est jamais exposé au modèle, il sert
    uniquement ici à décrire la base. Les requêtes du modèle, elles, passent par `executer`.
    """
    chemin = Path(chemin)
    if not chemin.is_file():
        raise RefusLecture(f"base introuvable : {chemin}")
    con = sqlite3.connect(f"file:{chemin}?mode=ro", uri=True)
    try:
        noms = [r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        tables = []
        for nom in noms:
            colonnes = [
                {"nom": r[1], "type": r[2] or "", "obligatoire": bool(r[3]),
                 "cle_primaire": bool(r[5])}
                for r in con.execute(f'PRAGMA table_info("{nom}")')
            ]
            cles = [
                {"colonne": r[3], "table_cible": r[2], "colonne_cible": r[4]}
                for r in con.execute(f'PRAGMA foreign_key_list("{nom}")')
            ]
            tables.append({"nom": nom, "colonnes": colonnes, "cles_etrangeres": cles})
        return tables
    finally:
        con.close()


def _jsonable(valeur):
    if isinstance(valeur, bytes):
        return valeur.hex()
    return valeur
