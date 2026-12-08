# Mémoire du projet (relue par l'étudiant)

Faits durables que l'agent doit connaître d'une session à l'autre : définitions, conventions,
décisions. Une ligne par fait, avec sa date et sa source. Ce qui est propre à un client, un
dépôt ou un cas va dans la mémoire longue (Hindsight), pas ici.

## Environnement et versions installées (17/11/2026)

- OpenCode **2.2.5** installé globalement : `npm install -g @opencode/cli@2.2.5` → binaire `opencode` dans `~/AppData/Roaming/npm` (source : `opencode --version`).
- LiteLLM **1.109.1** avec l'extra proxy : `uv tool install --python 3.12 "litellm[proxy]==1.109.1"` → exécutables `litellm`, `litellm-proxy` dans `~/.local/bin` (source : `litellm --version` → `1.109.1`).
- `uv` **0.13.9** disponible dans `~/.local/bin`, absent du PATH par défaut sous Windows (source : `uv --version`).
- Hindsight **1.2.1** : installé sous Linux via `uv tool install hindsight-api==1.2.1` (exécutables `hindsight-api`, `hindsight-admin`, `hindsight-worker`, `hindsight-local-mcp`). Sous Windows, toujours bloqué (voir la section Blocages).

## Piège : le Python par défaut est 32 bits (17/11/2026)

- `python` pointe sur `C:/PySchool/3.10-32-bit/python` (3.10.2, **32 bits**) ; `python3` est un stub WindowsApps.
- Conséquence : uv cible `win32`, et `uv tool install "litellm[proxy]==1.109.1"` échoue avec `psycopg-binary>=3.2.0 has no wheels with a matching platform tag (e.g. win32)`.
- Règle : **toute** commande uv doit forcer un interpréteur 64 bits — `uv python install 3.12`, puis `--python 3.12` pour `uv tool install` et `uv venv`. Le venv du dépôt est `uv venv --python 3.12 .venv` → CPython **3.12.16** x86_64 (source : sortie de `uv venv`).
- Le venv se trouve dans `.venv/Scripts/` sous Windows et `.venv/bin/` ailleurs : ne jamais coder un de ces chemins en dur.

## Piège : LiteLLM plante sous Windows sans UTF-8 forcé (17/11/2026)

- Sans variable d'environnement, le démarrage échoue par `UnicodeEncodeError: 'charmap' codec can't encode characters in position 5-7` : la bannière de démarrage de LiteLLM contient des caractères absents de cp1252 quand stdout est redirigé (source : `.journaux/litellm.log`).
- Correctif retenu : `scripts/demarrer.sh` exporte `PYTHONUTF8=1` et `PYTHONIOENCODING=utf-8` avant de lancer LiteLLM ; le lanceur MCP les transmet aussi au serveur.

## Intégration des composants (17/11/2026)

- Réseau entièrement local : LiteLLM sur `127.0.0.1:4000`, serveur OpenCode sur `127.0.0.1:4096`, MCP en stdio (aucune exposition externe).
- `litellm.yaml` expose deux alias : `principal` → `openai/deepseek-v4.1-flash`, `rapide` → `openai/mimo-v2.6-flash`, tous deux sur `https://opencode.ai/inference/go/v1` (offre OpenCode Go, en-tête `x-opencode-session` obligatoire, clé `OPENCODE_API_KEY`) ; `drop_params: true`, `num_retries: 2`. L'agent ne connaît que les alias, le changement de fournisseur se fait dans ce fichier (source : `litellm.yaml`).
- `general_settings.master_key` lit `LITELLM_KEY` : vérifié, `/v1/models` renvoie **401 sans en-tête** `Authorization` et la liste `principal`/`rapide` avec (source : appels curl).
- `opencode.json` est **conforme au schéma officiel** `https://opencode.ai/config.json` (validation par `jsonschema`, pas de relecture à l'œil) ; `opencode models` liste bien `projet/principal` et `projet/rapide`.
- Trajet complet vérifié le 24/11/2026 avec une vraie clé : `POST /v1/chat/completions` sur LiteLLM → 200, `opencode run` (`--standalone` et `--server`) → réponse, et outil MCP `total_par_produit` exécuté pour « clavier » → 2100 avec le calcul `1200 + 900`.
- `--standalone` est nécessaire pour les tests : sinon OpenCode réutilise son service d'arrière-plan, lancé avec l'ancien environnement (piège rencontré : la requête partait vers le port 4000 au lieu du LiteLLM de test).
- Serveur MCP : `opencode mcp list` → `✓ projet  connected` ; outils exposés `total_par_produit` et `enregistrer_note` ; un `ToolError` traversé tel quel jusqu'à l'appelant, message lisible par le modèle.
- Un premier appel à `/api/mcp` peut renvoyer `"data": []` : la connexion MCP est paresseuse, l'appel suivant renvoie `connected`.
- `scripts/demarrer.sh` refuse de démarrer si `GROQ_API_KEY` ou `OPENCODE_SERVER_PASSWORD` manquent dans `.env` ; il ajoute `~/.local/bin`, le dossier npm global et `C:/Program Files/nodejs` au PATH.

## Décisions de configuration (17/11/2026)

- Le serveur MCP **ne s'appelle pas** par `.venv/bin/python` : `opencode.json` utilise `["node", "scripts/serveur-mcp.mjs"]`, un lanceur qui choisit `.venv/Scripts/python.exe` (Windows) ou `.venv/bin/python` (Linux/macOS). Motif : l'ancienne valeur provoquait `MCP server process exited with code 1 : Le chemin d'accès spécifié est introuvable` sous Windows, et Node est déjà requis par OpenCode (source : `scripts/serveur-mcp.mjs`, `opencode mcp list`).
- `requirements.txt` épingle `mcp==2.3.0` : cette version expose `mcp.server.mcpserver.MCPServer`, pas `mcp.server.fastmcp.FastMCP` (source : import testé).
- `.env` est créé par `cp .env.example .env` et n'est jamais versionné ; `.gitignore` couvre `.env`, `.venv*/`, `__pycache__/`, `sortie/`, `.journaux/` (source : `.gitignore`).

## Données de référence (17/11/2026)

- `donnees/chinook.sqlite` : Chinook v1.4.5, **1 067 008 octets**, `sha256 bdf635be69850bd3be09c9a2dbeef7ddfb80036bd3ef3381383cd03b61e4a61a` — toutes les valeurs attendues des évaluations en dépendent (source : `sha256sum`).
- Valeurs de contrôle vérifiées : 412 factures ; CA total **2328,60** (identique par `Invoice.Total` et par `sum(UnitPrice*Quantity)`) ; USA 523,06 / Canada 303,96 / France 195,10 ; Rock 826,65 (Latin 382,14, Metal 261,36) ; 59 clients ; 3503 pistes ; 11 tables ; `PRAGMA integrity_check` = `ok`.
- `donnees/ventes.csv` est un jeu jouet (`mois,produit,montant` ; produits `clavier`, `souris`) utilisé par les outils d'exemple de `outils/serveur.py`, à remplacer par les outils du sujet.

## Déploiement Linux de la mémoire longue (24/11/2026)

- Hindsight 1.2.1 tourne sur `127.0.0.1:8888` avec PostgreSQL 18 + pgvector 0.8.7 dans un conteneur Docker `hindsight-db` (`pgvector/pgvector:pg18`), publié sur `127.0.0.1:5433` uniquement ; migrations appliquées au premier démarrage (source : `deploiement/hindsight.compose.yml`, `GET /health` → `database: connected`).
- Hindsight appelle **LiteLLM**, pas Groq directement : `HINDSIGHT_API_LLM_PROVIDER=openai`, `HINDSIGHT_API_LLM_BASE_URL=http://127.0.0.1:4000/v1`, `HINDSIGHT_API_LLM_MODEL=principal`, clé = `LITELLM_KEY`. Un seul fournisseur à changer (`litellm.yaml`) pour les deux usages.
- Embeddings locaux sur CPU (`HINDSIGHT_API_EMBEDDINGS_LOCAL_FORCE_CPU=true`, `BAAI/bge-small-en-v1.5`, 384 dimensions) : aucun appel réseau pour vectoriser, et pas de GPU sur la machine.
- `HINDSIGHT_API_WORKER_ID=hindsight-local` : sans identifiant stable, les tâches asynchrones d'un ancien nom d'hôte restent bloquées (avertissement au démarrage).
- Une banque par client ; création par `PUT /v1/default/banks/{bank}` (`POST` renvoie 405). Retain : `POST .../memories` avec `{"items":[{"content","document_id"}]}` ; recall : `POST .../memories/recall` avec `{"query"}`.
- Vérifié de bout en bout : retain d'une phrase sur `client-demo` → 3192 jetons consommés (extraction réelle), recall de la même question → 1 résultat contenant la phrase. Le 401/403 précédent venait uniquement de la clé Groq absente, pas du montage.
- Le mot de passe PostgreSQL généré est dans `.secrets/hindsight.env` (ignoré par git), jamais dans `.env` ni dans le code.
- `scripts/demarrer-hindsight.sh` / `scripts/arreter-hindsight.sh` : démarrage et arrêt idempotents (le premier crée le secret s'il manque et attend `/health` avant de rendre la main).

## Pièges d'exploitation Linux (24/11/2026)

- Un `&` simple ne suffit pas : le service meurt avec le shell qui l'a lancé. `scripts/demarrer.sh` et `demarrer-hindsight.sh` utilisent `setsid nohup` et écrivent un PID dans `.journaux/`.
- Les scripts versionnés depuis Windows arrivent en mode `644` : il faut `chmod +x scripts/*.sh` après un clone, sinon `Permission denied`.
- `opencode run` **sans** `--standalone` ni `--server` échoue par `requires an endpoint baseURL` : il interroge le service d'arrière-plan, qui n'a pas l'environnement du dépôt. Utiliser `--standalone` ou `--server http://opencode:$OPENCODE_SERVER_PASSWORD@127.0.0.1:4096`.
- `LITELLM_URL` n'est pas dans `.env` : `scripts/demarrer.sh` le construit à partir de `LITELLM_PORT`. Toute commande `opencode` lancée à la main doit l'exporter, sinon le fournisseur `projet` n'a pas de `baseURL`.

## Blocages (17/11/2026, Windows)

- Sous Windows, `hindsight-api==1.2.1` reste impossible : métapaquet vers `hindsight-api-slim[all]==1.2.1`, qui exige `pgvector>=0.4.1` et `psycopg2-binary`, et tire `torch>=2.11` + `sentence-transformers` (plusieurs Go).
- PostgreSQL 18 **est** installé et le service `postgresql-x64-18` tourne, mais **pgvector est absent** de `C:/Program Files/PostgreSQL/18/share/extension` : c'est le vrai verrou, pas Docker.
- Docker n'est pas installé (`docker: command not found`) et **WSL 2 non plus** (`wsl -l -v` → « Le Sous-système Windows pour Linux n'est pas installé »). Les deux demandent les droits administrateur et un redémarrage.
- Le plan général précise que Hindsight est « indispensable au sujet n°4, facultative ailleurs » : AURA (sujet n°2) peut fonctionner sans. Sur Linux, le blocage est levé (section précédente).

## Conventions (17/11/2026)

- Ne jamais lire, afficher ni écrire `.env` ; aucune clé dans le code ni dans les traces.
- Les calculs et règles métier sont du code dans les outils MCP, jamais du texte de prompt.
- Une écriture n'est jamais autorisée sans règle `ask` (ou un refus explicite) dans `opencode.json`.
- Après tout changement d'outil, de prompt, de skill ou de règle : `python checks/verifier.py`, puis `python evals/evaluer.py --etiquette <version>`, puis une ligne dans `docs/registre-des-changements.md`. Un commit par changement.
- Ne jamais inventer de résultats : ils viennent de `evals/resultats/` et des traces de sessions (source : `AGENTS.md`).
