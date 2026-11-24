# Règles de l'espace de travail

Ce dépôt est un système agentique construit sur OpenCode. Ces règles valent pour tout agent qui y
travaille, y compris un assistant de code utilisé pour développer le projet.

## Organisation
- `opencode.json` : fournisseur (via LiteLLM), agents, permissions, serveurs MCP.
- `outils/serveur.py` : les outils du projet (serveur MCP typé). Tout nouvel outil y est déclaré,
  avec son niveau A à D, puis sa règle dans `opencode.json`.
- `checks/` : contrôles déterministes ; `evals/` : jeu de cas et résultats par version.
- `notes/` : ce que le projet a appris (limites, décisions) ; `progress.md` : l'état du travail.
- `.agents/skills/` : savoir-faire réutilisables (SKILL.md).

## Règles
- Ne jamais lire, afficher ni écrire `.env`. Aucune clé dans le code ni dans les traces.
- Les calculs, contrôles et règles métier sont du code dans les outils, jamais du texte de prompt.
- Une écriture n'est jamais autorisée sans règle `ask` dans `opencode.json` (ou un refus explicite).
- Après tout changement d'outil, de prompt, de skill ou de règle : `python checks/verifier.py`,
  puis `python evals/evaluer.py --etiquette <version>`, puis une ligne dans
  `docs/registre-des-changements.md`. Un commit par changement.
- Ne jamais inventer de résultats : ils viennent de `evals/resultats/` et des traces des sessions.
