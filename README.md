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
Prérequis : Python 3.12, Node 22, git, `uv`.

```
npm install -g @opencode/cli@2.2.5
uv tool install "litellm[proxy]==1.109.1"
uv venv .venv && uv pip install -p .venv -r requirements.txt
cp .env.example .env        # renseigner GROQ_API_KEY et OPENCODE_SERVER_PASSWORD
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
Après avoir démarré OpenCode, lancez le frontend dans un autre terminal :
```
cd frontend
npm install
npm run dev
```
Ouvrez l'adresse Vite indiquée dans le terminal (par défaut `http://localhost:5173`), puis connectez-vous
avec les identifiants Basic Auth du serveur. Laissez l'adresse du serveur vide pour utiliser le proxy
local vers `127.0.0.1:4096`. Pour une autre adresse, définissez `AURA_OPENCODE_URL` dans l'environnement
avant de lancer `npm run dev`. Une connexion directe à un serveur distant nécessite que CORS soit activé.
Le mot de passe saisi dans l'interface reste en mémoire et n'est pas stocké.

## Résultats
À écrire : pass^k par version, jetons, limites observées, ce qui a changé et pourquoi.
