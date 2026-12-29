# Titre du projet

**Projet :** clé et titre · **Étudiant :** nom · **Version :** v0

> Espace de départ du projet annuel AI Builder. Remplacez chaque bloc « À écrire » ; supprimez
> cette note quand le README décrit votre projet.

## Le problème
À écrire : l'utilisateur, ce qui se passe aujourd'hui, ce qui change s'il est résolu
(reprise de `docs/01-probleme.md`).

## Le système
Un système agentique configuré sur OpenCode :

| Couche | Dans ce dépôt |
|---|---|
| Harnais | `opencode.json` : fournisseur, agents, permissions, serveurs MCP |
| Fournisseur | `litellm.yaml` : alias de modèles, second fournisseur, reprises |
| Outils | `outils/serveur.py` : serveur MCP typé ; chaque outil a son niveau A à D |
| Règles et savoir-faire | `AGENTS.md`, `.agents/skills/*/SKILL.md` |
| Mémoire | `notes/memoire.md` (faits durables) ; mémoire longue Hindsight si le sujet l'exige |
| Déterminisme | `checks/verifier.py`, tests des outils, contrôles métier dans le code |
| Évaluation et amélioration | `evals/` : jeu de cas, pass^k, comparaison de versions ; `docs/registre-des-changements.md` |
| Interface | interface web d'OpenCode, puis l'interface du projet (React, assistant-ui) |

## Installer
Prérequis : Python 3.12, Node 22/npm, Docker Compose, git et `uv`.

```
npm install -g @opencode/cli@2.2.5
uv tool install "litellm[proxy]==1.109.1"
uv venv .venv && uv pip install -p .venv -r requirements.txt
cp .env.example .env        # renseigner OPENCODE_API_KEY et OPENCODE_SERVER_PASSWORD
```

## Lancer
```
./scripts/demarrer.sh                         # LiteLLM puis le serveur OpenCode
. .venv/bin/activate                          # Windows : .venv/Scripts/activate
python checks/verifier.py                     # contrôles déterministes
python evals/evaluer.py --etiquette v0 --k 3
./scripts/arreter.sh
```
Pour converser avec l'agent : interface web d'OpenCode sur `http://127.0.0.1:4096`
(utilisateur `opencode`, mot de passe de `.env`), ou `opencode` dans un terminal ouvert à la racine.

## Interface web AURA
Une seule commande construit la PWA puis démarre LiteLLM, PostgreSQL/Hindsight et le serveur AURA
(les instances OpenCode privées sont lancées à la première requête de chaque compte) :

```
./scripts/demarrer-app.sh
```

Ouvrez `http://127.0.0.1:8000`, créez un compte et utilisez le lien de vérification affiché en mode
local. Connectez-vous ensuite avec l’adresse e-mail et le mot de passe choisis. Le serveur crée un
processus OpenCode et un répertoire privé par compte; les mots de passe sont hachés et la session
navigateur utilise un cookie HttpOnly. L’application peut être installée depuis le navigateur et
son shell est disponible hors ligne; les API et les données de compte ne sont jamais mises en cache.

Le mode de vérification local est réservé à une écoute `127.0.0.1`/`localhost`. Avant toute
exposition réseau, configurez SMTP (`AURA_AUTH_DEV_MODE=false`, `AURA_SMTP_*`), `AURA_WEB_ORIGIN`,
`AURA_ALLOWED_ORIGINS` si nécessaire et `AURA_COOKIE_SECURE=true` sous HTTPS. Ne publiez pas
directement le port OpenCode; le frontend parle uniquement au serveur AURA. Les comptes, sessions
OpenCode et sorties sont isolés sous `donnees/application/`; la mémoire utilise une banque Hindsight
distincte pour chaque compte.

Pour créer un compte administrateur et un compte utilisateur de démarrage, renseignez les quatre
variables `AURA_SEED_ADMIN_EMAIL`, `AURA_SEED_ADMIN_PASSWORD`, `AURA_SEED_USER_EMAIL` et
`AURA_SEED_USER_PASSWORD` dans votre environnement local avant le lancement. Le seed est
idempotent, marque ces adresses comme vérifiées et ne remplace jamais le mot de passe ou le rôle
d'un compte existant. Les mots de passe doivent faire au moins 12 caractères; ne les mettez pas
dans Git. Le rôle admin est stocké et affiché, mais les fonctions de gestion réservées aux admins
ne sont pas encore implémentées.

Le lanceur vérifie l’état de santé des composants et arrête les processus qu’il a démarrés à la
fermeture avec `Ctrl+C`. `./scripts/demarrer.sh` reste le lanceur historique du serveur OpenCode
partagé pour la CLI et les évaluations automatisées.
La recette navigateur est décrite dans [docs/recette-manuelle.md](./docs/recette-manuelle.md);
recréez son PDF avec `.venv/bin/python scripts/recette_pdf.py`.

## Résultats
À écrire : pass^k par version, jetons, limites observées, ce qui a changé et pourquoi.
