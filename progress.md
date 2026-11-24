# État du projet

| Date | Fait | Prochaine étape | Blocage |
|---|---|---|---|
| 17/11/2026 | chaîne vérifiée : OpenCode 2.2.5 ↔ LiteLLM 1.109.1 ↔ serveur MCP (vivants, authentifiés, outils listés) ; portabilité Windows corrigée (lanceur MCP, UTF-8, PATH) | Renseigner `GROQ_API_KEY` dans `.env` | Hindsight : pgvector absent de PostgreSQL 18, Docker et WSL 2 non installés |
| 24/11/2026 | déploiement Linux complet : Hindsight 1.2.1 + pgvector 0.8.7 (Docker), LiteLLM 1.109.1, OpenCode 2.2.5 ; réponse réelle via LiteLLM et via `opencode run`, outil MCP `total_par_produit` exécuté, retain → recall Hindsight vérifié ; `evals/evaluer.py --etiquette v1 --k 3` → pass^3 2/3 | stabiliser `total-cite` (le modèle omet le détail `1200 + 900` 1 fois sur 3) | — |
