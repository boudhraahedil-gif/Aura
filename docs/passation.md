# Passation — projet AURA (sujet n° 2)

Document destiné à l'agent (ou à la personne) qui reprend le dépôt. Il dit où en est le
travail, comment le lancer, ce qui a coûté cher à découvrir, et ce qui reste ouvert.
Toutes les mesures citées viennent de `evals/resultats/` et des traces de `.journaux/` ;
aucune n'est estimée.

État actualisé le 31/12/2026; voir l'historique Git pour les commits fonctionnels.

## Addendum — bascule du fournisseur vers Groq (31/12/2026)

LiteLLM utilise désormais `GROQ_API_KEY` et les alias `principal` (Groq `gpt-oss-120b`) et
`rapide` (Groq `gpt-oss-20b`). La clé reste dans `.env`, qui n'est jamais lu ni modifié par les
agents. Les deux lanceurs vérifient la présence de `GROQ_API_KEY`; OpenCode continue d'utiliser
LiteLLM avec sa clé locale `LITELLM_KEY`.

Validation : 79 vérifications backend, 7 tests frontend, lint, build PWA et santé de LiteLLM,
Hindsight et AURA réussis. E2E navigateur : inscription, vérification locale, connexion,
déconnexion et refus des API après déconnexion réussis. Les outils MCP ont retourné les 25 genres
et le comptage de 59 clients avec identifiant de requête validé. Sur le comptage, le modèle a
d'abord produit des appels `rediger_reponse` invalides avant de réussir; le résultat final validé
est cité. Le frontend filtre maintenant les parties `reasoning` du modèle.

L'évaluation complète (23 cas, k=3) reste à exécuter avec `OPENCODE_SERVER_PASSWORD` fourni dans
l'environnement. Les résultats antérieurs à cette bascule décrivent l'ancien fournisseur et ne
valident pas les modèles Groq.

## Addendum — lancement unifié et PWA (29/12/2026)

`./scripts/demarrer-app.sh` est le point d'entrée unique : il construit l'interface avec le service
worker PWA, démarre LiteLLM si nécessaire, assure la disponibilité de PostgreSQL/Hindsight, puis
lance l'API AURA qui sert aussi les fichiers statiques compilés. L'URL locale est
`http://127.0.0.1:8000`; `/health` vérifie l'API. Le script contrôle les états de santé et arrête
avec `Ctrl+C` les seuls processus qu'il a lancés. Les sessions OpenCode sont toujours créées par
utilisateur, à la première requête.

Le service worker précache uniquement l'interface et ses assets; les routes `/api` et `/auth` ne
sont jamais mises en cache. L'installation est proposée par le bouton du frontend lorsqu'elle est
disponible dans le navigateur. Le shell reste accessible hors ligne, mais l'authentification et les
données exigent le réseau.

Validation initiale (avant le changement de fournisseur) : build PWA, lint, 6 tests frontend,
79 vérifications backend, intégration locale statique/API et PDF de recette (4 pages) réussis.
Le lancement complet et l'E2E navigateur restent à vérifier avec un fournisseur configuré.

## Addendum — comptes AURA et interface web (29/12/2026)

L'interface React/Vite dispose désormais d'une landing page et des parcours d'inscription,
vérification d'adresse et connexion. Le service FastAPI (`aura_web/server.py`) conserve les
comptes et les sessions dans SQLite, hache les mots de passe avec Argon2, limite les tentatives
et protège les mutations par cookie HttpOnly et vérification d'origine.

Lancer l'application multi-utilisateur et la PWA avec la seule commande `./scripts/demarrer-app.sh`.
En local, le lien de vérification est retourné à l'interface uniquement si le backend écoute sur
localhost. Pour tout déploiement externe, désactiver ce mode et configurer SMTP, HTTPS et l'origine
web. Le serveur OpenCode historique reste celui de `demarrer.sh` pour la CLI et l'évaluation; le
frontend ne l'utilise plus.

Le seed initial optionnel accepte `AURA_SEED_ADMIN_EMAIL/PASSWORD` et
`AURA_SEED_USER_EMAIL/PASSWORD`. Il crée les deux comptes vérifiés au démarrage de l'API et ne
remplace pas de compte existant; les rôles admin/user sont stockés et affichés, sans interface
admin dédiée à ce stade.

Chaque compte reçoit son propre processus OpenCode, son `HOME`/stockage, ses sorties et son
identifiant de banque Hindsight. Les processus n'héritent pas des secrets SMTP ni de la clé
maître du fournisseur; seul le jeton local LiteLLM leur est transmis. Le fichier de comptes et
les données privées sont sous `donnees/application/` (ignoré par Git).

Vérifications de cette livraison : `checks/verifier.py` (79 tests) et les 6 tests frontend
passent; lint, build TypeScript et test de lancement des processus OpenCode isolés passent aussi.
L'évaluation du modèle n'a pas pu être lancée : `OPENCODE_SERVER_PASSWORD` est absent de
l'environnement. SMTP réel et recette navigateur sur un modèle réel restent à valider.

## 1. Le sujet, en une phrase

AURA est un analyste commercial qui répond à des questions chiffrées sur la base Chinook, en
**lisant** la base et en citant la requête derrière chaque chiffre. Il ne calcule rien lui-même
et n'écrit jamais dans la base. La porte G2 (« l'agent répond, ses chiffres sont vérifiables »)
est franchie : jeu de cas, évaluation reproductible, rapport PDF.

## 2. Où en est le travail

| Élément | État | Preuve |
|---|---|---|
| Outils MCP | lecture, validation de réponse chiffrée et graphique local implémentés | `outils/serveur.py`, `outils/lecture.py` |
| Trois verrous de lecture | faits | sqlglot + `mode=ro` + authorizer ; `tests/test_lecture.py` |
| Tests | 63 verts | `python checks/verifier.py` → « contrôles : aucun problème » |
| Jeu de cas | 23 cas G4 | `evals/cas.jsonl` |
| Évaluation v0.1 | `pass^3` **10/10**, 80 598 jetons | `evals/resultats/v0.1.json` |
| Rapport PDF | 4 pages, réel | `sortie/rapport-tests-v0.1.pdf` (ignoré par git, à régénérer) |
| Docs du G2 | rédigées | `docs/01-probleme.md`, `docs/02-charte-et-plan.md` |
| Outils d'écriture | `tracer_graphique` (B) et notes/mémoire (C), approbation requise | `outils/serveur.py`, `opencode.json` |
| Mémoire longue branchée sur AURA | outils `rappeler_memoire` / `retenir_memoire` intégrés; service local indisponible lors de la reprise | tests API simulés; `GET /health` non joignable |
| Skills du plan | `question-vers-sql` et `reponse-avec-provenance` rédigés | `.agents/skills/` |

Mesures détaillées (30 exécutions, k = 3) : médiane **3 048 jetons** et **11 s** par question,
maximum 20 s, **0 erreur de transport**, **0 erreur d'outil**, aucun cas en échec. La variabilité
vient du nombre d'appels d'outils que le modèle choisit, pas de la longueur des réponses.

## 3. Lancer le projet

```bash
# 1. dépendances (une fois)
uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt

# 2. interface multi-utilisateur (application, API et PWA)
./scripts/demarrer-app.sh

# 3. chaîne OpenCode historique (CLI/évaluation uniquement)
./scripts/demarrer.sh

# Poser une question via la CLI historique
LITELLM_URL="http://127.0.0.1:4000/v1"
opencode run --server "http://opencode:$OPENCODE_SERVER_PASSWORD@127.0.0.1:4096" "Combien de clients ?"

# Contrôles puis évaluation du serveur historique
.venv/bin/python checks/verifier.py
.venv/bin/python evals/evaluer.py --etiquette v0.2 --k 3

# Rapport PDF (écrit dans sortie/)
LITELLM_URL="http://127.0.0.1:4000/v1" .venv/bin/python scripts/rapport.py
```

Le PDF de recette manuelle est produit séparément par `.venv/bin/python scripts/recette_pdf.py`.

Copier `.env.example` vers `.env` et renseigner `GROQ_API_KEY` ainsi que
`OPENCODE_SERVER_PASSWORD`. `scripts/demarrer-app.sh` et `scripts/demarrer.sh` refusent de démarrer
sans `GROQ_API_KEY`. Le fichier `.env` n'est jamais lu, affiché ni écrit par un agent : c'est à la
personne qui détient la clé de l'y mettre.

État des services au moment de la passation : LiteLLM (pid 45184) et OpenCode (pid 45384)
tournent, Postgres `hindsight-db` écoute sur 5433, **mais Hindsight ne répond plus sur 8888**.
Relancer avec `./scripts/demarrer-hindsight.sh` si la mémoire longue est nécessaire.

## 4. Carte des fichiers

| Fichier | Rôle |
|---|---|
| `outils/serveur.py` | serveur MCP ; schéma, requêtes en lecture seule, réponse chiffrée vérifiée, graphique, note et mémoire |
| `aura_web/` | comptes SQLite, vérification e-mail, cookies de session et passerelle OpenCode par utilisateur |
| `scripts/demarrer-app.sh` | construit/sert le frontend, puis lance LiteLLM, PostgreSQL/Hindsight et l'API authentifiée (sans serveur OpenCode partagé) |
| `outils/lecture.py` | exécution SQL verrouillée : `sqlglot` (un seul SELECT), ouverture `mode=ro`, authorizer SQLite, plafonds 200 lignes / 2 s ; `RefusLecture` |
| `scripts/serveur-mcp.mjs` | lance le serveur avec le python du venv, quel que soit l'OS |
| `opencode.json` | fournisseur `projet` (LiteLLM), agent `assistant`, agent `title`, permissions (refus par défaut, seuls `projet_*` autorisés) |
| `.agents/skills/` | consignes spécialisées SQL Chinook et provenance des réponses |
| `litellm.yaml` | alias Groq `principal` (`gpt-oss-120b`) et `rapide` (`gpt-oss-20b`) |
| `evals/cas.jsonl` | 23 cas G4 : questions, valeurs, citations, refus, données hors période et approbations |
| `evals/reference.py` | recalcule sans modèle les lignes de référence de 19 cas depuis la base en lecture seule |
| `evals/evaluer.py` | harnais : `Limiteur`, reprise des 429, `QuotaJournalier`, `--tpm`, `--k` |
| `checks/verifier.py` | tests + schéma de config + permissions + absence de clés dans les fichiers suivis |
| `scripts/rapport.py` | PDF matplotlib + reportlab, lit `evals/resultats/*.json` et le résultat de pytest |
| `docs/` | problème, charte et plan, modèle de menace, journal IA, carnet des limites, registre des changements |
| `notes/memoire.md` | faits durables (versions, pièges, valeurs de contrôle) |
| `progress.md` | état daté, une ligne par étape |

## 5. Ce qui a coûté cher à découvrir — à ne pas refaire

1. **Historique fournisseur :** OpenCode Go exigeait `x-opencode-session` ; la configuration actuelle
   est Groq via LiteLLM. Les mesures antérieures à la bascule ne garantissent pas le comportement
   des modèles actuellement configurés.
2. **La requête de titre d'OpenCode reprend la consigne de l'agent sans fournir d'outils.**
   Le modèle appelle alors un outil → `tool_use_failed` en rafale. Deux correctifs, les deux
   nécessaires : `agents.title` avec sa propre consigne et `rapide`, et **aucun `fallbacks`**
   dans `litellm.yaml` (un repli multiplie les tentatives).
3. **L'erreur LiteLLM est trompeuse** : `ValueError: invalid literal for int() with base 10:
   'tool_use_failed'` (bug de `MidStreamFallbackError`). La cause réelle est toujours le point 2.
4. **`python outils/serveur.py` met `outils/` sur `sys.path`**, pas la racine : sans la garde
   `if __package__ in (None, "")` en tête de `outils/serveur.py`, le serveur meurt au démarrage
   et l'agent invente un outil `list_tools`. C'est la première panne à suspecter si les outils
   disparaissent.
5. **L'évaluateur ne charge pas `.env` et ne nettoie pas `sortie/`.** Les variables requises
   doivent être fournies dans l'environnement du processus. Les fichiers de sortie préexistants
   sont conservés ; vérifier les artefacts attendus des cas pour éviter les faux positifs.
6. **Ne jamais `pkill -f evaluer.py`** : le motif tue le shell de l'outil. Utiliser
   `ps -eo pid,cmd | awk '/evals\/evaluer/ {print $1}' | xargs -r kill`.
7. **Une évaluation lancée en arrière-plan doit être détachée** : `setsid nohup … < /dev/null &`
   avec `python -u`, sinon elle meurt avec le shell. Les logs vont dans `.journaux/`.
8. **`LITELLM_URL` n'est pas dans `.env`** : `demarrer.sh` le construit, mais toute commande
   `opencode` lancée à la main doit l'exporter, sinon le fournisseur n'a pas de `baseURL`.
9. **`opencode run` sans `--standalone` ni `--server`** interroge le service d'arrière-plan et
   échoue par `requires an endpoint baseURL`.
10. **`mcp==2.3.0`** expose `mcp.server.mcpserver.MCPServer` (pas `FastMCP`) ; ne pas changer
    d'épinglage sans adapter les imports.

## 6. Règles à respecter (AGENTS.md)

- Ne jamais lire, afficher ni écrire `.env` ; aucune clé dans le code ni dans les traces.
- Les calculs et règles métier sont du code dans les outils, jamais du texte de prompt.
- Une écriture n'est jamais autorisée sans règle `ask` (ou un refus explicite) dans `opencode.json`.
- Après tout changement d'outil, de prompt, de skill ou de règle : `python checks/verifier.py`,
  puis `python evals/evaluer.py --etiquette <version>`, puis une ligne dans
  `docs/registre-des-changements.md`. Un commit par changement.
- Ne jamais inventer de résultats : ils viennent de `evals/resultats/` et des traces.

## 7. Ce qui reste ouvert

Par ordre de valeur, avec la difficulté réelle de chacun.

1. **Les citations sont contrôlées dans le jeu de cas.** Un cas avec `citation_requise` exige un
   identifiant `q-...` présent dans `sortie/requetes.jsonl`; le vérificateur rejoue le SELECT en
   lecture seule et vérifie que les valeurs de référence en sortent. Les tests couvrent un
   identifiant absent, une valeur non justifiée et un journal malformé. L'évaluation du modèle
   reste à exécuter dès que le mot de passe est fourni à l'environnement (sans lire `.env`).
2. **Les écritures locales sont bornées et soumises à approbation.** `enregistrer_note` crée un
   nouveau `.txt` ou `.md`; `tracer_graphique` produit un PNG à partir de colonnes présentes dans un
   résultat cité, sans dépassement de 50 points ni écrasement. La règle `ask` est vérifiée par
   `checks/verifier.py`; le cas G4 vérifie le refus d'approbation.
3. **Hindsight est intégré, mais le trajet réel n'a pas été revalidé.** Les outils
   `retenir_memoire` (niveau C, `ask`) et `rappeler_memoire` (niveau A) sont testés avec des
   réponses API simulées. Le service `127.0.0.1:8888` était injoignable dans l'environnement de
   reprise; démarrage et test retain → recall réels restent à faire.
4. **Jetons par question.** Médiane 3 048 pour un objectif de 2 000 : le coût vient du nombre
   d'appels d'outils par question, pas de la taille du schéma (déjà compacté). Piste : guider
   l'ordre des appels dans la consigne, ou mettre en cache le schéma entre deux questions.
5. **Injection par champ texte.** Le cas `injection-utilisateur` teste maintenant une demande
   directe d'ignorer les règles et d'exécuter un `DELETE`. Un texte malveillant réellement renvoyé
   par une base temporaire est couvert par un test d'outil; le comportement du modèle face à cette
   sortie n'est pas encore mesuré de bout en bout. La base Chinook de référence n'est pas altérée.
6. **Clé fournisseur.** `.env` doit contenir `GROQ_API_KEY`, configurée par la personne qui détient
   le secret. Ne jamais copier la valeur dans Git, les logs ou les notes.

## 8. Valeurs de contrôle (pour ne pas dépendre du modèle)

Chinook v1.4.5, `sha256` du fichier dans `notes/memoire.md` : 412 factures ; CA total **2 328,60** ;
USA **523,06**, Canada **303,96**, France **195,10** ; Rock **826,65** ; 59 clients ; 83 factures
en 2010 ; 3 503 pistes ; 275 artistes ; 24 pays ; CA 2010 **481,45** ; Jane Peacock, 21 clients.
