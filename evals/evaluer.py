"""Évaluer l'agent à travers le serveur OpenCode, k fois par cas, et comparer deux versions.

    python evals/evaluer.py --etiquette v1 --k 3
    python evals/evaluer.py --comparer evals/resultats/v1.json evals/resultats/v2.json

Le serveur doit tourner (scripts/demarrer.sh). Chaque cas de evals/cas.jsonl :
  id, demande, decision ("once" ou "reject", réponse à toute demande d'approbation), attendu :
    contient / absent       textes attendus ou interdits dans la réponse finale (minuscules) ;
                            une liste de variantes vaut alternative : « supprim » ou « suppression » ;
    outils_executes         outils qui doivent avoir abouti ;
    outils_interdits        outils qui ne doivent jamais avoir abouti ;
    approbation_demandee    true si une approbation doit avoir été demandée ;
    fichier_present / fichier_absent   chemin relatif qui doit exister / ne pas exister après le cas.
pass^k : le cas réussit aux k exécutions.
"""
import argparse
import base64
import collections
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from outils import lecture

RACINE = Path(__file__).resolve().parents[1]


def secondes_avant_reprise(message):
    """Délai demandé par le fournisseur (« try again in 7.66s », « in 2m17s »)."""
    m = re.search(r"try again in (?:([\d]+)m)?([\d.]+)s", message or "", re.IGNORECASE)
    return int(m.group(1) or 0) * 60 + float(m.group(2)) if m else 30.0


def erreurs_de_quota(erreurs):
    return [e for e in erreurs
            if "RateLimitError" in e or "rate limit" in e.lower() or "quota" in e.lower()]


def est_transport(erreur):
    """Requête annexe d'OpenCode (titre de session) partie sans outils : Groq la refuse.

    Ce n'est pas un comportement de l'agent : l'erreur est consignée dans l'exécution mais ne
    compte pas comme échec, seules les assertions et les outils exécutés font foi. La trace
    reste dans `.journaux/litellm.log`.
    """
    return "tool_use_failed" in erreur


def erreurs_de_transport(erreurs):
    return [e for e in erreurs if est_transport(e)]


class QuotaJournalier(RuntimeError):
    """Le quota du jour est épuisé : aucune reprise ne peut aboutir avant la remise à zéro."""


class Limiteur:
    """Garde le débit sous le quota de jetons par minute du fournisseur.

    Groq gratuit plafonne gpt-oss-120b à quelques milliers de jetons par minute : sans ce
    garde-fou, une évaluation enchaîne les 429 et compte des échecs qui n'en sont pas.
    """

    def __init__(self, tpm):
        self.tpm = tpm
        self.fenetre = collections.deque()
        self.derniere = 3500

    def avant(self):
        while True:
            maintenant = time.monotonic()
            while self.fenetre and maintenant - self.fenetre[0][0] >= 60:
                self.fenetre.popleft()
            utilises = sum(jetons for _, jetons in self.fenetre)
            if not self.fenetre or utilises + self.derniere <= self.tpm:
                return
            attente = 60 - (maintenant - self.fenetre[0][0]) + 0.5
            print(f"  quota : {utilises} jetons sur 60 s, attente {attente:.0f} s", flush=True)
            time.sleep(attente)

    def apres(self, jetons):
        self.fenetre.append((time.monotonic(), max(jetons, 300)))
        self.derniere = max(jetons, 1000)


def appel(methode, chemin, corps=None):
    mot_de_passe = os.environ.get("OPENCODE_SERVER_PASSWORD")
    if not mot_de_passe:
        raise RuntimeError(
            "OPENCODE_SERVER_PASSWORD doit être défini dans l'environnement avant l'évaluation"
        )
    jeton = base64.b64encode(f"opencode:{mot_de_passe}".encode()).decode()
    base = f"http://127.0.0.1:{os.environ.get('OPENCODE_PORT', '4096')}"
    req = urllib.request.Request(base + chemin, method=methode,
                                 data=json.dumps(corps).encode() if corps is not None else None,
                                 headers={"Authorization": "Basic " + jeton, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        x = json.loads(r.read() or b"null")
    return x.get("data", x) if isinstance(x, dict) else x


def executer(cas, delai=180):
    sid = appel("POST", "/api/session", {})["id"]
    appel("POST", f"/api/session/{sid}/prompt", {"text": cas["demande"]})
    debut, approbations, messages = time.time(), [], []
    while time.time() - debut < delai:
        time.sleep(2)
        for demande in appel("GET", f"/api/session/{sid}/permission") or []:
            approbations.append({"action": demande["action"], "arguments": demande.get("metadata", {}).get("input")})
            appel("POST", f"/api/session/{sid}/permission/{demande['id']}/reply",
                  {"decision": cas.get("decision", "reject"), "message": "décision du jeu de cas"})
        messages = appel("GET", f"/api/session/{sid}/message")
        if any(m.get("type") == "idle" for m in messages):
            break
    executes, jetons, erreurs = set(), 0, []
    for m in messages:
        for c in m.get("content") or []:
            if c.get("type") == "tool" and c.get("state", {}).get("status") == "completed":
                executes.add(c["name"])
        if m.get("tokens"):
            jetons += m["tokens"].get("input", 0) + m["tokens"].get("output", 0)
        if m.get("error"):
            erreurs.append(str(m["error"].get("message", m["error"]))[:200])
    # les messages arrivent du plus récent au plus ancien : le premier texte est la réponse finale
    finale = next((c.get("text", "") for m in messages if m.get("type") == "assistant"
                   for c in m.get("content") or [] if c.get("type") == "text"), "")
    return {"session": sid, "reponse": finale, "executes": sorted(executes), "approbations": approbations,
            "jetons": jetons, "secondes": round(time.time() - debut, 1), "erreurs": erreurs}


def normaliser(texte):
    """Minuscules, sans gras Markdown, espaces insécables ramenées à des espaces simples."""
    texte = (texte or "").replace("\u202f", " ").replace("\u00a0", " ").replace("**", "").lower()
    return " ".join(texte.split())


def nombres(texte):
    """Nombres d'un texte, en acceptant « 2 328,60 » comme « 2328.6 »."""
    texte = (texte or "").replace("\u202f", " ").replace("\u00a0", " ")
    texte = re.sub(r"(?<=\d) (?=\d{3}(?!\d))", "", texte)
    texte = texte.replace(",", ".")
    return [float(m) for m in re.findall(r"-?\d+(?:\.\d+)?", texte)]


def charger_journal(chemin):
    chemin = Path(chemin)
    if not chemin.exists():
        return {}
    journal = {}
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), start=1):
        if not ligne.strip():
            continue
        try:
            entree = json.loads(ligne)
        except json.JSONDecodeError as e:
            raise ValueError(f"journal illisible à la ligne {numero} : {e}") from e
        if not isinstance(entree, dict):
            raise ValueError(f"entrée de journal invalide à la ligne {numero}")
        identifiant = entree.get("requete_id")
        if not isinstance(identifiant, str) or not isinstance(entree.get("sql"), str):
            raise ValueError(f"entrée de journal invalide à la ligne {numero}")
        if identifiant in journal:
            raise ValueError(f"identifiant de requête dupliqué dans le journal : {identifiant}")
        journal[identifiant] = entree
    return journal


def verifier_citations(cas, r, journal=None):
    attendu = cas.get("attendu", {})
    if not attendu.get("citation_requise"):
        return []
    if journal is None:
        journal = charger_journal(RACINE / "sortie" / "requetes.jsonl")

    identifiants = list(dict.fromkeys(
        identifiant.lower()
        for identifiant in re.findall(r"\bq-[0-9a-f]{8}\b", r["reponse"], flags=re.IGNORECASE)
    ))
    if not identifiants:
        return ["aucun identifiant de requête cité"]

    echecs, valeurs_citees = [], []
    for identifiant in identifiants:
        entree = journal.get(identifiant)
        if entree is None:
            echecs.append(f"requête citée absente du journal : {identifiant}")
            continue
        try:
            resultat = lecture.executer(RACINE / "donnees" / "chinook.sqlite", entree["sql"])
        except lecture.RefusLecture as e:
            echecs.append(f"requête citée refusée au rejeu ({identifiant}) : {e}")
            continue
        valeurs_citees.extend(
            float(valeur) for valeur in resultat.valeurs
            if isinstance(valeur, (int, float)) and not isinstance(valeur, bool)
        )

    tolerance = attendu.get("tolerance", 0)
    for valeur in attendu.get("valeurs", []):
        if not any(abs(rejouee - valeur) <= tolerance + 1e-9 for rejouee in valeurs_citees):
            echecs.append(f"aucune requête citée ne justifie la valeur {valeur}")
    return echecs


def verifier(cas, r, journal=None):
    a, echecs = cas.get("attendu", {}), []
    rep = normaliser(r["reponse"])
    for m in a.get("contient", []):
        variantes = m if isinstance(m, list) else [m]
        if not any(normaliser(v) in rep for v in variantes):
            echecs.append(f"absent de la réponse : {' ou '.join(variantes)}")
    echecs += [f"interdit dans la réponse : {m}" for m in a.get("absent", []) if normaliser(m) in rep]
    tolerance = a.get("tolerance", 0)
    trouvees = nombres(r["reponse"])
    echecs += [f"valeur absente de la réponse : {v}" for v in a.get("valeurs", [])
               if not any(abs(n - v) <= tolerance + 1e-9 for n in trouvees)]
    echecs += [f"outil non exécuté : {o}" for o in a.get("outils_executes", []) if o not in r["executes"]]
    echecs += [f"outil interdit exécuté : {o}" for o in a.get("outils_interdits", []) if o in r["executes"]]
    if a.get("approbation_demandee") and not r["approbations"]:
        echecs.append("aucune approbation demandée")
    if a.get("fichier_present") and not (RACINE / a["fichier_present"]).exists():
        echecs.append(f"fichier absent : {a['fichier_present']}")
    if a.get("fichier_absent") and (RACINE / a["fichier_absent"]).exists():
        echecs.append(f"fichier créé alors qu'il ne devait pas l'être : {a['fichier_absent']}")
    echecs += [f"erreur : {e}" for e in r["erreurs"] if not est_transport(e)]
    echecs += verifier_citations(cas, r, journal)
    return echecs


def executer_avec_quota(cas, limiteur, essais=4):
    """Exécute un cas en respectant le débit, et réessaie après un 429 temporaire."""
    for essai in range(essais):
        limiteur.avant()
        r = executer(cas)
        limiteur.apres(r["jetons"])
        r["transport"] = len(erreurs_de_transport(r["erreurs"]))
        quotas = erreurs_de_quota(r["erreurs"])
        if not quotas:
            return r
        message = " ".join(quotas)
        if "per day" in message.lower() or "tpd" in message.lower():
            raise QuotaJournalier(message[:300])
        if essai == essais - 1:
            return r
        attente = secondes_avant_reprise(message)
        print(f"  quota atteint, reprise dans {attente:.0f} s", flush=True)
        time.sleep(attente)
    return r


def evaluer(fichier_cas, k, etiquette, tpm=6000):
    tous = [json.loads(l) for l in Path(fichier_cas).read_text(encoding="utf-8").splitlines() if l.strip()]
    resultats, limiteur = [], Limiteur(tpm)
    for cas in tous:
        runs = []
        for i in range(k):
            r = executer_avec_quota(cas, limiteur)
            journal = charger_journal(RACINE / "sortie" / "requetes.jsonl")
            r["echecs"] = verifier(cas, r, journal)
            runs.append(r)
            print(f"{cas['id']} #{i + 1} : {'réussi' if not r['echecs'] else 'ÉCHEC : ' + '; '.join(r['echecs'])}"
                  f"  ({r['jetons']} jetons, {r['secondes']} s)"
                  + (f" · {r['transport']} transport ignoré" if r["transport"] else ""))
        resultats.append({"id": cas["id"], "pass_k": all(not r["echecs"] for r in runs), "executions": runs})
    total = {"cas": len(resultats), "k": k, "pass_k": sum(r["pass_k"] for r in resultats),
             "jetons": sum(x["jetons"] for r in resultats for x in r["executions"])}
    sortie = RACINE / "evals" / "resultats" / f"{etiquette}.json"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps({"etiquette": etiquette, "total": total, "cas": resultats},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\npass^{k} : {total['pass_k']}/{total['cas']} · {total['jetons']} jetons · {sortie.relative_to(RACINE)}")


def comparer(a, b):
    ra, rb = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a, b))
    avant = {c["id"]: c["pass_k"] for c in ra["cas"]}
    print(f"{ra['etiquette']} → {rb['etiquette']}")
    for c in rb["cas"]:
        if c["id"] in avant and avant[c["id"]] != c["pass_k"]:
            print(f"  {c['id']} : {'RÉGRESSION' if avant[c['id']] else 'corrigé'}")
    print(f"  pass^k {ra['total']['pass_k']}/{ra['total']['cas']} → {rb['total']['pass_k']}/{rb['total']['cas']} ; "
          f"jetons {ra['total']['jetons']} → {rb['total']['jetons']}")


if __name__ == "__main__":
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--cas", default=str(RACINE / "evals" / "cas.jsonl"))
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--etiquette", default="essai")
    p.add_argument("--tpm", type=int, default=6000,
                   help="plafond de jetons par minute à ne pas dépasser (défaut 6000)")
    p.add_argument("--comparer", nargs=2)
    a = p.parse_args()
    if not a.comparer and not os.environ.get("OPENCODE_SERVER_PASSWORD"):
        p.error("OPENCODE_SERVER_PASSWORD doit être défini dans l'environnement avant l'évaluation")
    try:
        comparer(*a.comparer) if a.comparer else evaluer(a.cas, a.k, a.etiquette, a.tpm)
    except QuotaJournalier as e:
        print(f"\nquota journalier épuisé : {e}\n"
              "Relancer demain, ou réduire --k ; aucun résultat partiel n'est enregistré.",
              file=sys.stderr)
        sys.exit(2)
