# État du projet

| Date | Fait | Prochaine étape | Blocage |
|---|---|---|---|
| 08/12/2026 | évaluateur durci : ne lit plus `.env` et ne supprime plus `sortie/`; 2 tests ciblés verts | vérification des citations (faite ci-dessous) | mot de passe OpenCode absent de l'environnement courant; évaluation modèle bloquée |
| 08/12/2026 | citations contrôlées dans l'évaluateur : ID trouvé dans le journal et SELECT relancé en lecture seule pour vérifier les valeurs | compléter la couverture G4 et les cas d'injection | évaluation modèle bloquée par le mot de passe absent de l'environnement |
| 17/11/2026 | chaîne vérifiée : OpenCode 2.2.5 ↔ LiteLLM 1.109.1 ↔ serveur MCP (vivants, authentifiés, outils listés) ; portabilité Windows corrigée (lanceur MCP, UTF-8, PATH) | Renseigner `GROQ_API_KEY` dans `.env` | Hindsight : pgvector absent de PostgreSQL 18, Docker et WSL 2 non installés |
| 24/11/2026 | déploiement Linux complet : Hindsight 1.2.1 + pgvector 0.8.7 (Docker), LiteLLM 1.109.1, OpenCode 2.2.5 ; réponse réelle via LiteLLM et via `opencode run`, outil MCP `total_par_produit` exécuté, retain → recall Hindsight vérifié ; `evals/evaluer.py --etiquette v0 --k 3` → pass^3 2/3 (jeu d'exemple) | passer au sujet AURA | — |
| 24/11/2026 | AURA : `outils/lecture.py` (sqlglot, `mode=ro`, authorizer), `decrire_schema` + `executer_requete`, 21 tests au vert, 10 cas de référence avec `valeurs`/`tolerance`, docs du G2 rédigés, `scripts/rapport.py` (PDF), évaluation cadencée (`--tpm`) et reprise des 429 ; modèle `deepseek-v4.1-flash` via OpenCode Go ; `evals/evaluer.py --etiquette v0.1 --k 3` → pass^3 **10/10** (80 598 jetons) | porter la quantité de jetons sous 2 000 par question et couvrir l'injection par champ texte | — |
