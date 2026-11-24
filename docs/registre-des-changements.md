# Registre des changements

Chaque changement du prompt, d'un outil, du modèle ou de la porte est une nouvelle version,
évaluée avant et après sur le même jeu de cas.

| Version | Date | Changement | Raison | pass^k avant → après | Régressions |
|---|---|---|---|---|---|
| v0 | | dépôt de départ | | | |
| v1 | 24/11/2026 | déploiement Linux : Hindsight 1.2.1 + PostgreSQL/pgvector (Docker), LiteLLM 1.109.1, OpenCode 2.2.5 ; scripts `demarrer-hindsight.sh` / `arreter-hindsight.sh` ; `setsid` dans `demarrer.sh` | rendre la mémoire longue et l'agent exécutables sur la machine cible | — → **2/3** (k=3) | `total-cite` échoue 1 fois sur 3 (le calcul `1200 + 900` n'est pas recopié) |
