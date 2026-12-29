"""Serveur MCP du projet AURA : les outils que l'agent peut appeler.

Règles :
- chaque outil a des entrées et une sortie typées (Pydantic) ;
- un échec prévu lève ToolError : son message est transmis au modèle, qui peut corriger l'appel ;
- les calculs, contrôles et règles métier sont faits ici, par le programme, jamais par le modèle ;
- chaque outil d'écriture a son niveau (A à D) et sa règle d'approbation dans opencode.json.

L'agent ne calcule rien : il interroge la base par `executer_requete` et cite la requête.
"""
import json
import math
import os
import re
import secrets
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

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
SORTIE_CONFIG = Path(os.environ.get("AURA_SORTIE_DIR", RACINE / "sortie")).expanduser()
SORTIE = SORTIE_CONFIG if SORTIE_CONFIG.is_absolute() else RACINE / SORTIE_CONFIG
JOURNAL = SORTIE / "requetes.jsonl"
HINDSIGHT_URL = "http://127.0.0.1:8888"
HINDSIGHT_BANK = os.environ.get("AURA_HINDSIGHT_BANK", "aura")
MAX_RESULTATS_CACHES = 200
RESULTATS_CACHES: OrderedDict[str, "Resultat"] = OrderedDict()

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


class ValeurCitee(BaseModel):
    valeur: float = Field(allow_inf_nan=False)
    requete_id: str = Field(pattern=r"^q-[0-9a-f]{8}$")


class Reponse(BaseModel):
    texte: str
    valeurs: list[ValeurCitee]


class Graphique(BaseModel):
    fichier: str
    requete_id: str
    nb_points: int


class Note(BaseModel):
    fichier: str
    octets: int


class MemoireRetenue(BaseModel):
    banque: str
    document_id: str
    elements: int


class Souvenir(BaseModel):
    identifiant: str | None = None
    texte: str


class RappelMemoire(BaseModel):
    souvenirs: list[Souvenir]
    tronque: bool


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
    resultat = Resultat(requete_id=identifiant, but=but, colonnes=r.colonnes, lignes=r.lignes,
                        nb_lignes=len(r.lignes), tronque=r.tronque, duree_ms=r.duree_ms)
    RESULTATS_CACHES[identifiant] = resultat
    RESULTATS_CACHES.move_to_end(identifiant)
    while len(RESULTATS_CACHES) > MAX_RESULTATS_CACHES:
        RESULTATS_CACHES.popitem(last=False)
    return resultat


@mcp.tool()
def rediger_reponse(texte: str, valeurs: list[ValeurCitee]) -> Reponse:
    """Niveau A (lecture). Vérifie les valeurs chiffrées contre le résultat cité, tolérance 0,01."""
    if not texte.strip():
        raise ToolError("réponse refusée : le texte ne peut pas être vide")

    valeurs_validees = []
    for valeur in valeurs:
        if valeur.requete_id not in texte:
            raise ToolError(f"identifiant de requête absent du texte : {valeur.requete_id}")
        resultat = RESULTATS_CACHES.get(valeur.requete_id)
        if resultat is None:
            raise ToolError(f"résultat de requête absent ou expiré : {valeur.requete_id}")
        disponibles = [
            float(cellule) for ligne in resultat.lignes for cellule in ligne
            if isinstance(cellule, (int, float)) and not isinstance(cellule, bool)
        ]
        if not any(abs(disponible - valeur.valeur) <= 0.01 for disponible in disponibles):
            raise ToolError(
                f"valeur {valeur.valeur} absente de {valeur.requete_id}; "
                f"valeurs disponibles : {disponibles}"
            )
        valeurs_validees.append(valeur.valeur)

    nombres_texte = _nombres_texte(texte)
    for nombre in nombres_texte:
        if nombre.is_integer() and 1900 <= nombre <= 2099:
            continue
        if not any(abs(nombre - validee) <= 0.01 for validee in valeurs_validees):
            raise ToolError(f"valeur non justifiée dans le texte : {nombre}")
    for validee in valeurs_validees:
        if not any(abs(nombre - validee) <= 0.01 for nombre in nombres_texte):
            raise ToolError(f"valeur validée absente du texte : {validee}")
    return Reponse(texte=texte, valeurs=valeurs)


@mcp.tool()
def tracer_graphique(
    requete_id: str,
    colonne_x: str,
    colonne_y: str,
    titre: str,
    type_graphique: Literal["barres", "ligne"],
) -> Graphique:
    """Niveau B (écriture locale, approbation requise). Trace au plus 50 lignes d'une requête."""
    if not re.fullmatch(r"q-[0-9a-f]{8}", requete_id):
        raise ToolError("identifiant de requête refusé")
    resultat = RESULTATS_CACHES.get(requete_id)
    if resultat is None:
        raise ToolError(f"résultat de requête absent ou expiré : {requete_id}")
    if resultat.tronque:
        raise ToolError("requête tronquée : affinez-la avant de tracer un graphique")
    if not resultat.lignes:
        raise ToolError("résultat vide : aucun graphique à tracer")
    if len(resultat.lignes) > 50:
        raise ToolError("trop de points : limiter le graphique à 50 lignes")
    if not titre.strip() or len(titre) > 160:
        raise ToolError("titre refusé : fournir entre 1 et 160 caractères")
    def index_colonne(nom: str) -> int:
        indices = [i for i, colonne in enumerate(resultat.colonnes) if colonne == nom]
        if not indices:
            raise ToolError(f"colonne inconnue dans la requête : {nom!r}")
        if len(indices) > 1:
            raise ToolError(f"colonne ambiguë dans la requête : {nom!r}")
        return indices[0]

    index_x = index_colonne(colonne_x)
    index_y = index_colonne(colonne_y)
    if index_x == index_y:
        raise ToolError("les axes x et y doivent utiliser deux colonnes différentes")

    abscisses = []
    ordonnees = []
    for ligne in resultat.lignes:
        if len(ligne) != len(resultat.colonnes):
            raise ToolError("résultat invalide : nombre de colonnes incohérent")
        x, y = ligne[index_x], ligne[index_y]
        if isinstance(x, str):
            if len(x) > 200:
                raise ToolError("valeur de l'axe x trop longue (maximum 200 caractères)")
        elif (not isinstance(x, (int, float)) or isinstance(x, bool)
              or not math.isfinite(float(x))):
            raise ToolError("valeur d'axe x invalide : utiliser un texte ou un nombre fini")
        if (not isinstance(y, (int, float)) or isinstance(y, bool)
                or not math.isfinite(float(y))):
            raise ToolError("valeur d'axe y invalide : utiliser des nombres finis")
        abscisses.append(x)
        ordonnees.append(y)

    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError as e:
        raise ToolError("dépendance matplotlib indisponible pour tracer le graphique") from e

    nom_fichier = f"graphique-{secrets.token_hex(4)}.png"
    repertoire = _repertoire_sortie()
    chemin = repertoire / nom_fichier
    figure = Figure(figsize=(8, 5))
    FigureCanvasAgg(figure)
    axe = figure.subplots()
    if type_graphique == "barres":
        axe.bar(abscisses, ordonnees)
    else:
        axe.plot(abscisses, ordonnees, marker="o")
    axe.set(title=titre, xlabel=colonne_x, ylabel=colonne_y)
    figure.tight_layout()
    try:
        with chemin.open("xb") as fichier:
            figure.savefig(fichier, format="png", dpi=150)
    except FileExistsError as e:
        raise ToolError(f"graphique déjà existant, aucun écrasement effectué : {nom_fichier}") from e
    except OSError as e:
        raise ToolError(f"écriture du graphique impossible : {e}") from e

    return Graphique(fichier=f"sortie/{nom_fichier}", requete_id=requete_id,
                     nb_points=len(abscisses))


@mcp.tool()
def enregistrer_note(nom: str, texte: str) -> Note:
    """Niveau C (écriture locale, approbation requise). Crée une note .txt ou .md dans sortie/."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.(?:txt|md)", nom, re.IGNORECASE):
        raise ToolError("nom refusé : utiliser un nom simple de 1 à 64 caractères, suivi de .txt ou .md")
    if not texte.strip():
        raise ToolError("texte refusé : la note ne peut pas être vide")
    if len(texte.encode("utf-8")) > 20_000:
        raise ToolError("texte refusé : la note dépasse 20 000 octets")

    repertoire = _repertoire_sortie()
    try:
        chemin = repertoire / nom
        with chemin.open("x", encoding="utf-8") as fichier:
            fichier.write(texte)
    except FileExistsError as e:
        raise ToolError(f"note déjà existante, aucun écrasement effectué : {nom}") from e
    except OSError as e:
        raise ToolError(f"écriture de la note impossible : {e}") from e

    return Note(fichier=f"sortie/{nom}", octets=len(texte.encode("utf-8")))


@mcp.tool()
def rappeler_memoire(question: str) -> RappelMemoire:
    """Niveau A (lecture). Rappelle le contexte durable du projet depuis Hindsight local."""
    if not question.strip() or len(question) > 500:
        raise ToolError("question refusée : fournir entre 1 et 500 caractères")
    reponse = _requete_hindsight(
        "POST", f"/v1/default/banks/{HINDSIGHT_BANK}/memories/recall", {"query": question})
    resultats = reponse.get("results")
    if not isinstance(resultats, list):
        raise ToolError("réponse Hindsight invalide : champ results absent")
    souvenirs = []
    for resultat in resultats[:5]:
        if not isinstance(resultat, dict) or not isinstance(resultat.get("text"), str):
            raise ToolError("réponse Hindsight invalide : souvenir sans texte")
        souvenirs.append(Souvenir(
            identifiant=resultat.get("id"),
            texte=resultat["text"],
        ))
    return RappelMemoire(souvenirs=souvenirs, tronque=len(resultats) > len(souvenirs))


@mcp.tool()
def retenir_memoire(contenu: str) -> MemoireRetenue:
    """Niveau C (écriture mémoire, approbation requise). Retient un fait durable dans Hindsight."""
    if not contenu.strip() or len(contenu) > 4_000:
        raise ToolError("contenu refusé : fournir entre 1 et 4 000 caractères")
    document_id = f"aura-{secrets.token_hex(8)}"
    _requete_hindsight("PUT", f"/v1/default/banks/{HINDSIGHT_BANK}", {
        "name": "AURA",
        "mission": "Mémoriser le contexte durable du projet AURA.",
        "disposition": {"empathy": 3, "literalism": 4, "skepticism": 4},
    })
    reponse = _requete_hindsight(
        "POST",
        f"/v1/default/banks/{HINDSIGHT_BANK}/memories",
        {"async": False, "items": [{
            "content": contenu,
            "context": "Contexte durable du projet AURA",
            "document_id": document_id,
        }]},
    )
    nombre = reponse.get("items_count")
    if (reponse.get("success") is not True or not isinstance(nombre, int)
            or isinstance(nombre, bool) or nombre < 1):
        raise ToolError("réponse Hindsight invalide : mémoire non confirmée")
    return MemoireRetenue(
        banque=HINDSIGHT_BANK, document_id=document_id, elements=nombre)


def _requete_hindsight(methode: str, chemin: str, contenu: dict) -> dict:
    requete = Request(
        HINDSIGHT_URL + chemin,
        method=methode,
        data=json.dumps(contenu).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(requete, timeout=120) as reponse:
            corps = reponse.read()
    except HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:300]
        raise ToolError(f"Hindsight a répondu HTTP {e.code} : {detail}") from e
    except URLError as e:
        raise ToolError(f"Hindsight local inaccessible : {e.reason}") from e
    try:
        resultat = json.loads(corps)
    except json.JSONDecodeError as e:
        raise ToolError("réponse Hindsight invalide : JSON illisible") from e
    if not isinstance(resultat, dict):
        raise ToolError("réponse Hindsight invalide : objet JSON attendu")
    return resultat


def _nombres_texte(texte: str) -> list[float]:
    texte = re.sub(r"\bq-[0-9a-f]{8}\b", " ", texte, flags=re.IGNORECASE)
    texte = texte.replace("\u202f", " ").replace("\u00a0", " ")
    texte = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "", texte).replace(",", ".")
    return [float(nombre) for nombre in re.findall(r"-?\d+(?:\.\d+)?", texte)]


def _repertoire_sortie() -> Path:
    racine_config = os.environ.get("AURA_SORTIE_ROOT")
    racine = (
        Path(racine_config).expanduser().resolve()
        if racine_config
        else RACINE.resolve()
    )
    chemin = SORTIE.absolute()
    try:
        relatif = chemin.relative_to(racine)
    except ValueError as e:
        raise ToolError("répertoire de sortie refusé") from e
    courant = racine
    for partie in relatif.parts:
        if partie in {".", ".."}:
            raise ToolError("répertoire de sortie refusé")
        courant = courant / partie
        if courant.is_symlink():
            raise ToolError("répertoire de sortie refusé")
    try:
        SORTIE.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise ToolError(f"répertoire de sortie inaccessible : {e}") from e
    if SORTIE.is_symlink() or not SORTIE.resolve().is_relative_to(racine):
        raise ToolError("répertoire de sortie refusé")
    return SORTIE


def _journaliser(identifiant: str, but: str, sql: str, r: lecture.ResultatLecture) -> None:
    """Chaque exécution laisse une trace : c'est la preuve de la requête derrière le chiffre."""
    try:
        _repertoire_sortie()
        if JOURNAL.is_symlink():
            raise ToolError("journal des requêtes refusé")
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
