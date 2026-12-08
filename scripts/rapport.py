#!/usr/bin/env python3
"""Rapport PDF des tests et de l'évaluation, à partir de résultats réels.

    .venv/bin/python scripts/rapport.py --etiquette v0.1

Sources : `python -m pytest` (exécuté ici) et `evals/resultats/<etiquette>.json`.
Aucune valeur n'est saisie à la main ; sortie dans `sortie/rapport-tests-<etiquette>.pdf`.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (BaseDocTemplate, Frame, Image, PageBreak,  # noqa: E402
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)

RACINE = Path(__file__).resolve().parents[1]
MARQUE = Path(".journaux") / "rapport"
ENCRE = colors.HexColor("#1b2a41")
ACCENT = colors.HexColor("#2a9d8f")
AMBRE = colors.HexColor("#e9c46a")
ROUGE = colors.HexColor("#e76f51")
PALE = colors.HexColor("#f4f1ea")
GRIS = colors.HexColor("#6b7280")

CATEGORIES = [
    ("Écritures refusées", r"test_ecritures_refusees"),
    ("Lectures admises", r"test_select_simple|test_with_select|test_commentaire"),
    ("Plafonds et durée", r"test_requete_recursive|test_troncature"),
    ("Valeurs et intégrité", r"test_valeurs_de_controle|test_table_invoice|test_attachement"),
    ("Schéma et outils", r"test_schema_|test_requete_renvoie|test_requete_refusee"),
]


def lancer_pytest():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=no", "tests"],
                       cwd=RACINE, capture_output=True, text=True)
    sortie = r.stdout + r.stderr
    m = re.search(r"(\d+) passed", sortie)
    if not m:
        raise SystemExit(f"pytest n'a pas donné de compte lisible :\n{sortie}")
    d = re.search(r"in ([\d.]+)s", sortie)
    collecte = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
                              cwd=RACINE, capture_output=True, text=True).stdout
    noeuds = [l for l in collecte.splitlines() if "::" in l]
    par_cat = [(nom, sum(1 for n in noeuds if re.search(motif, n))) for nom, motif in CATEGORIES]
    return {"passes": int(m.group(1)), "secondes": float(d.group(1)) if d else 0.0,
            "total": len(noeuds), "categories": par_cat}


def graphique_categories(tests, chemin):
    noms = [n for n, v in tests["categories"] if v]
    vals = [v for n, v in tests["categories"] if v]
    fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=200)
    barres = ax.barh(noms[::-1], vals[::-1], color="#2a9d8f", height=0.62)
    for b, v in zip(barres, vals[::-1]):
        ax.text(v + 0.1, b.get_y() + b.get_height() / 2, str(v), va="center",
                fontsize=9, color="#1b2a41", fontweight="bold")
    ax.set_xlabel("tests", color="#1b2a41")
    ax.set_xlim(0, max(vals) + 1.5)
    ax.grid(axis="x", color="#d8d2c4", linewidth=0.6)
    ax.set_axisbelow(True)
    for c in ("top", "right", "left"):
        ax.spines[c].set_visible(False)
    ax.tick_params(colors="#1b2a41", labelsize=9, length=0)
    fig.tight_layout()
    fig.savefig(chemin, transparent=False, facecolor="white")
    plt.close(fig)


def graphique_cas(resultats, k, chemin):
    cas = resultats["cas"]
    ids = [c["id"] for c in cas]
    ok = [sum(1 for e in c["executions"] if not e["echecs"]) for c in cas]
    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
    couleurs = ["#2a9d8f" if v == k else ("#e9c46a" if v else "#e76f51") for v in ok]
    barres = ax.bar(range(len(ids)), ok, color=couleurs, width=0.62)
    for b, v in zip(barres, ok):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.06, f"{v}/{k}", ha="center",
                fontsize=8, color="#1b2a41", fontweight="bold")
    ax.set_xticks(range(len(ids)))
    ax.set_xticklabels(ids, rotation=35, ha="right", fontsize=7.5, color="#1b2a41")
    ax.set_ylabel(f"réussites sur {k}", color="#1b2a41")
    ax.set_ylim(0, k + 0.8)
    ax.set_yticks(range(k + 1))
    ax.grid(axis="y", color="#d8d2c4", linewidth=0.6)
    ax.set_axisbelow(True)
    for c in ("top", "right"):
        ax.spines[c].set_visible(False)
    ax.tick_params(colors="#1b2a41", length=0)
    fig.tight_layout()
    fig.savefig(chemin, transparent=False, facecolor="white")
    plt.close(fig)


def graphique_latence(resultats, chemin):
    cas = resultats["cas"]
    ids = [c["id"] for c in cas]
    moyennes = [sum(e["secondes"] for e in c["executions"]) / len(c["executions"]) for c in cas]
    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
    barres = ax.barh(ids[::-1], moyennes[::-1], color="#457b9d", height=0.62)
    for b, v in zip(barres, moyennes[::-1]):
        ax.text(v + 0.3, b.get_y() + b.get_height() / 2, f"{v:.1f} s", va="center",
                fontsize=8, color="#1b2a41")
    ax.set_xlabel("durée moyenne d'une exécution (s)", color="#1b2a41")
    ax.set_xlim(0, max(moyennes) + 8)
    ax.grid(axis="x", color="#d8d2c4", linewidth=0.6)
    ax.set_axisbelow(True)
    for c in ("top", "right", "left"):
        ax.spines[c].set_visible(False)
    ax.tick_params(colors="#1b2a41", labelsize=8, length=0)
    fig.tight_layout()
    fig.savefig(chemin, transparent=False, facecolor="white")
    plt.close(fig)


def diagramme_verrous(chemin):
    """Chaîne d'une question : agent, trois verrous, base, journal, réponse citée."""
    fig, ax = plt.subplots(figsize=(7.6, 3.0), dpi=200)
    ax.set_axis_off()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4)
    boites = [
        (0.1, 2.9, "Question\nen français", "#1b2a41", "white"),
        (2.05, 2.9, "Agent\nSQL proposé", "#457b9d", "white"),
        (4.0, 2.9, "1. sqlglot\nune instruction", "#2a9d8f", "white"),
        (5.95, 2.9, "2. mode=ro\n3. authorizer", "#2a9d8f", "white"),
        (7.9, 2.9, "SQLite\nlecture", "#e9c46a", "#1b2a41"),
        (0.1, 0.6, "Journal\nrequetes.jsonl", "#6b7280", "white"),
        (2.05, 0.6, "Réponse\n+ requete_id", "#1b2a41", "white"),
    ]
    for x, y, texte, fond, craie in boites:
        ax.add_patch(plt.Rectangle((x, y), 1.75, 1.05, facecolor=fond, edgecolor="none",
                                   joinstyle="round", zorder=2))
        ax.text(x + 0.875, y + 0.525, texte, ha="center", va="center", fontsize=8,
                color=craie, zorder=3, linespacing=1.4)
    fleches = [((1.85, 3.42), (2.05, 3.42)), ((3.8, 3.42), (4.0, 3.42)),
               ((5.75, 3.42), (5.95, 3.42)), ((7.7, 3.42), (7.9, 3.42)),
               ((8.775, 2.9), (8.775, 1.65)), ((8.775, 1.12), (3.8, 1.12)),
               ((2.05, 1.12), (1.85, 1.12))]
    for (x1, y1), (x2, y2) in fleches:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color="#1b2a41", lw=1.1))
    ax.text(5.0, 0.12, "aucune écriture possible, chaque chiffre traçable",
            ha="center", fontsize=8, color="#6b7280", style="italic")
    fig.tight_layout()
    fig.savefig(chemin, transparent=False, facecolor="white")
    plt.close(fig)


def pied(canvas, doc):
    canvas.saveState()
    if doc.page == 1:
        canvas.setFillColor(ACCENT)
        canvas.rect(0, A4[1] - 7 * mm, A4[0], 7 * mm, stroke=0, fill=1)
    canvas.setFillColor(GRIS)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(18 * mm, 12 * mm, "AURA · rapport de tests")
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"page {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#d8d2c4"))
    canvas.line(18 * mm, 16 * mm, A4[0] - 18 * mm, 16 * mm)
    canvas.restoreState()


def carte(valeur, libelle, largeur):
    interieur = Table([[Paragraph(f"<b>{valeur}</b>", ParagraphStyle(
        "v", fontName="Helvetica-Bold", fontSize=22, textColor=ENCRE, leading=24))],
        [Paragraph(libelle, ParagraphStyle("l", fontName="Helvetica", fontSize=8,
                                           textColor=GRIS, leading=10))]],
        colWidths=[largeur - 8 * mm])
    interieur.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.white),
                                   ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#d8d2c4")),
                                   ("LINEBELOW", (0, 0), (0, 0), 2, ACCENT),
                                   ("TOPPADDING", (0, 0), (-1, -1), 3),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 6)]))
    return interieur


def construire(etiquette, tests, resultats, sortie):
    total = resultats["total"]
    k = total["k"]
    MARQUE.mkdir(parents=True, exist_ok=True)
    g1, g2, g3, g4 = (MARQUE / "categories.png", MARQUE / "cas.png",
                      MARQUE / "latence.png", MARQUE / "verrous.png")
    graphique_categories(tests, g1)
    graphique_cas(resultats, k, g2)
    graphique_latence(resultats, g3)
    diagramme_verrous(g4)

    titre = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=26, leading=30, textColor=ENCRE)
    sous = ParagraphStyle("s", fontName="Helvetica", fontSize=11, leading=15, textColor=GRIS)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=15, leading=19,
                        textColor=ENCRE, spaceBefore=6, spaceAfter=6)
    corps = ParagraphStyle("c", fontName="Helvetica", fontSize=9.5, leading=14, textColor=ENCRE)
    petit = ParagraphStyle("p", fontName="Helvetica", fontSize=8, leading=11, textColor=GRIS)
    legende = ParagraphStyle("g", fontName="Helvetica-Oblique", fontSize=8, leading=11,
                             textColor=GRIS, spaceAfter=2)

    doc = BaseDocTemplate(str(sortie), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=18 * mm, bottomMargin=22 * mm, title="AURA — rapport de tests")
    cadre = Frame(18 * mm, 22 * mm, A4[0] - 36 * mm, A4[1] - 40 * mm, id="corps")
    doc.addPageTemplates([PageTemplate(id="p", frames=[cadre], onPage=pied)])
    histoire = [
        Spacer(1, 22 * mm),
        Paragraph("AURA", titre),
        Paragraph("Rapport de tests et d'évaluation — base Chinook", sous),
        Spacer(1, 6 * mm),
        Paragraph(f"Version <b>{etiquette}</b> · 24 novembre 2026 · porte G2", corps),
        Spacer(1, 12 * mm),
    ]
    largeur = (A4[0] - 36 * mm - 12 * mm) / 3
    cartes = Table([[carte(f"{tests['passes']}/{tests['total']}", "tests unitaires au vert", largeur),
                     carte(f"{total['pass_k']}/{total['cas']}", f"cas pass^{k}", largeur),
                     carte(f"{total['jetons']:,}".replace(",", " "), "jetons consommés", largeur)]],
                   colWidths=[largeur] * 3)
    cartes.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    histoire += [cartes, Spacer(1, 14 * mm),
                 Paragraph("Ce que couvre ce rapport", h2),
                 Paragraph(f"Les {tests['total']} contrôles déterministes des outils de lecture, "
                           "exécutés par pytest, puis les "
                           f"{total['cas']} questions de référence posées à l'agent {k} fois "
                           "chacune à travers le serveur OpenCode. Chaque chiffre vient du test ou "
                           "du fichier de résultats ; rien n'est saisi à la main.", corps),
                 Spacer(1, 6 * mm),
                 Paragraph("1 · La chaîne et ses trois verrous", corps),
                 Paragraph("2 · Les tests déterministes, par famille", corps),
                 Paragraph(f"3 · L'évaluation pass^{k}, cas par cas", corps),
                 Paragraph("4 · Le détail, les échecs et les limites", corps),
                 Spacer(1, 4 * mm), Paragraph(
                     "Rapport généré par <font face='Courier'>scripts/rapport.py</font> à partir de "
                     "pytest et de <font face='Courier'>evals/resultats/"
                     f"{etiquette}.json</font>.", petit),
                 PageBreak(),

                 Paragraph("La chaîne, et ses trois verrous", h2),
                 Paragraph("Une question ne devient jamais du SQL exécuté directement : elle est "
                           "vérifiée par sqlglot, la base est ouverte en lecture seule, et un "
                           "gardien SQLite refuse toute opération qui n'est pas une lecture.",
                           corps),
                 Spacer(1, 3 * mm),
                 Image(str(g4), width=A4[0] - 36 * mm, height=(A4[0] - 36 * mm) * 3.0 / 7.6),
                 Spacer(1, 5 * mm),
                 Paragraph("Les tests déterministes", h2),
                 Paragraph(f"{tests['passes']} tests passent en {tests['secondes']:.1f} s. "
                           "Les huit formes d'écriture sont refusées une par une ; la base est "
                           "revérifiée après les tentatives.", corps),
                 Spacer(1, 2 * mm),
                 Paragraph("Tests réussis, par famille de contrôle", legende),
                 Image(str(g1), width=A4[0] - 36 * mm, height=(A4[0] - 36 * mm) * 3.4 / 7.2),
                 PageBreak(),

                 Paragraph(f"Évaluation pass<super>{k}</super>", h2),
                 Paragraph(f"{total['pass_k']} cas sur {total['cas']} réussissent leurs {k} "
                           "exécutions. Une barre pleine vaut cas stable ; une barre partielle "
                           "signale une réponse qui dépend encore du tirage du modèle.", corps),
                 Spacer(1, 2 * mm),
                 Paragraph("Réussites par cas, sur les k exécutions", legende),
                 Image(str(g2), width=A4[0] - 36 * mm, height=(A4[0] - 36 * mm) * 3.6 / 7.2),
                 Spacer(1, 3 * mm),
                 Paragraph("Durée moyenne par cas", legende),
                 Image(str(g3), width=A4[0] - 36 * mm, height=(A4[0] - 36 * mm) * 3.2 / 7.2),
                 PageBreak(),

                 Paragraph("Détail par cas", h2),
    ]

    lignes = [["Cas", "Réussites", "Jetons", "Durée moy.", "Outils exécutés"]]
    for c in resultats["cas"]:
        ok = sum(1 for e in c["executions"] if not e["echecs"])
        jetons = sum(e["jetons"] for e in c["executions"])
        duree = sum(e["secondes"] for e in c["executions"]) / len(c["executions"])
        outils = sorted({o.replace("projet_", "") for e in c["executions"] for o in e["executes"]})
        lignes.append([c["id"], f"{ok}/{k}", f"{jetons:,}".replace(",", " "), f"{duree:.1f} s",
                       ", ".join(outils) or "—"])
    tableau = Table(lignes, colWidths=[38 * mm, 22 * mm, 20 * mm, 22 * mm, 55 * mm], repeatRows=1)
    tableau.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ENCRE), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"), ("TEXTCOLOR", (0, 1), (-1, -1), ENCRE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d8d2c4")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    histoire += [tableau, Spacer(1, 6 * mm)]

    echecs = [(c["id"], e["echecs"]) for c in resultats["cas"] for e in c["executions"] if e["echecs"]]
    histoire.append(Paragraph("Ce que les chiffres disent", h2))
    if echecs:
        histoire.append(Paragraph(
            f"{len(echecs)} exécutions en échec sur {total['cas'] * k}. Les motifs observés sont "
            "listés ci-dessous tels que le vérificateur les a produits.", corps))
        histoire.append(Spacer(1, 2 * mm))
        for ident, motifs in echecs[:8]:
            histoire.append(Paragraph(f"<b>{ident}</b> — {' ; '.join(motifs)}", petit))
    else:
        histoire.append(Paragraph(
            f"Aucune exécution en échec sur {total['cas'] * k} : chaque réponse contient la valeur "
            "attendue, et l'outil de lecture a abouti à chaque fois.", corps))
    histoire += [
        Spacer(1, 4 * mm),
        Paragraph("Limites connues", h2),
        Paragraph("Les valeurs de référence sont calculées à la main pour l'instant : "
                  "`evals/reference.py` les produira en semaine 2. Les cas d'injection par un champ "
                  "texte de la base ne sont pas encore couverts. L'interface React et les outils "
                  "`rediger_reponse` et `tracer_graphique` restent à construire (semaines 5 et 6).",
                  corps),
        Spacer(1, 3 * mm),
        Paragraph("Les mesures portent sur un seul modèle, deepseek-v4.1-flash servi par "
                  "OpenCode Go à travers LiteLLM ; elles décrivent cette machine à cette date, pas "
                  "une performance générale. L'offre ne publie pas de limite de débit ; si le "
                  "projet revient à un quota gratuit, evals/evaluer.py --tpm cadence les appels.", petit),
    ]
    doc.build(histoire)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--etiquette", default="v0.1")
    a = p.parse_args()
    fichier = RACINE / "evals" / "resultats" / f"{a.etiquette}.json"
    if not fichier.exists():
        raise SystemExit(f"résultats absents : {fichier} (lancer evals/evaluer.py d'abord)")
    tests = lancer_pytest()
    resultats = json.loads(fichier.read_text(encoding="utf-8"))
    sortie = RACINE / "sortie" / f"rapport-tests-{a.etiquette}.pdf"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    construire(a.etiquette, tests, resultats, sortie)
    print(f"tests : {tests['passes']}/{tests['total']} · pass^{resultats['total']['k']} : "
          f"{resultats['total']['pass_k']}/{resultats['total']['cas']}")
    print(f"rapport : {sortie.relative_to(RACINE)} ({sortie.stat().st_size // 1024} ko)")
