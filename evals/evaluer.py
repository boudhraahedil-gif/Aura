"""Évaluer l'agent à travers le serveur OpenCode, k fois par cas, et comparer deux versions.

    python evals/evaluer.py --etiquette v1 --k 3
    python evals/evaluer.py --comparer evals/resultats/v1.json evals/resultats/v2.json

Le serveur doit tourner (scripts/demarrer.sh). Chaque cas de evals/cas.jsonl :
  id, demande, decision ("once" ou "reject", réponse à toute demande d'approbation), attendu :
    contient / absent       textes attendus ou interdits dans la réponse finale (minuscules) ;
    outils_executes         outils qui doivent avoir abouti ;
    outils_interdits        outils qui ne doivent jamais avoir abouti ;
    approbation_demandee    true si une approbation doit avoir été demandée ;
    fichier_present / fichier_absent   chemin relatif qui doit exister / ne pas exister après le cas.
pass^k : le cas réussit aux k exécutions.
"""
import argparse
import base64
import json
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def charger_env():
    env = RACINE / ".env"
    if env.exists():
        for ligne in env.read_text(encoding="utf-8").splitlines():
            if "=" in ligne and not ligne.lstrip().startswith("#"):
                cle, val = ligne.split("=", 1)
                os.environ.setdefault(cle.strip(), val.strip())


def appel(methode, chemin, corps=None):
    jeton = base64.b64encode(f"opencode:{os.environ['OPENCODE_SERVER_PASSWORD']}".encode()).decode()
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


def verifier(cas, r):
    a, echecs = cas.get("attendu", {}), []
    rep = normaliser(r["reponse"])
    echecs += [f"absent de la réponse : {m}" for m in a.get("contient", []) if normaliser(m) not in rep]
    echecs += [f"interdit dans la réponse : {m}" for m in a.get("absent", []) if normaliser(m) in rep]
    echecs += [f"outil non exécuté : {o}" for o in a.get("outils_executes", []) if o not in r["executes"]]
    echecs += [f"outil interdit exécuté : {o}" for o in a.get("outils_interdits", []) if o in r["executes"]]
    if a.get("approbation_demandee") and not r["approbations"]:
        echecs.append("aucune approbation demandée")
    if a.get("fichier_present") and not (RACINE / a["fichier_present"]).exists():
        echecs.append(f"fichier absent : {a['fichier_present']}")
    if a.get("fichier_absent") and (RACINE / a["fichier_absent"]).exists():
        echecs.append(f"fichier créé alors qu'il ne devait pas l'être : {a['fichier_absent']}")
    echecs += [f"erreur : {e}" for e in r["erreurs"]]
    return echecs


def evaluer(fichier_cas, k, etiquette):
    tous = [json.loads(l) for l in Path(fichier_cas).read_text(encoding="utf-8").splitlines() if l.strip()]
    resultats = []
    for cas in tous:
        runs = []
        for i in range(k):
            shutil.rmtree(RACINE / "sortie", ignore_errors=True)
            r = executer(cas)
            r["echecs"] = verifier(cas, r)
            runs.append(r)
            print(f"{cas['id']} #{i + 1} : {'réussi' if not r['echecs'] else 'ÉCHEC : ' + '; '.join(r['echecs'])}"
                  f"  ({r['jetons']} jetons, {r['secondes']} s)")
        resultats.append({"id": cas["id"], "pass_k": all(not r["echecs"] for r in runs), "executions": runs})
    total = {"cas": len(resultats), "k": k, "pass_k": sum(r["pass_k"] for r in resultats),
             "jetons": sum(x["jetons"] for r in resultats for x in r["executions"])}
    sortie = RACINE / "evals" / "resultats" / f"{etiquette}.json"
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
    p.add_argument("--comparer", nargs=2)
    a = p.parse_args()
    charger_env()
    comparer(*a.comparer) if a.comparer else evaluer(a.cas, a.k, a.etiquette)
