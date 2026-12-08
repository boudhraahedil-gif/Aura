# Registre des changements

Chaque changement du prompt, d'un outil, du modèle ou de la porte est une nouvelle version,
évaluée avant et après sur le même jeu de cas.

| Version | Date | Changement | Raison | pass^k avant → après | Régressions |
|---|---|---|---|---|---|
| v0 | 24/11/2026 | dépôt de départ : outils d'exemple `total_par_produit` / `enregistrer_note`, 3 cas, déploiement Linux (Hindsight 1.2.1 + pgvector, LiteLLM 1.109.1, OpenCode 2.2.5) | établir la mesure de référence de l'installation | — → **2/3** (k=3) | `total-cite` échoue 1 fois sur 3 (calcul non recopié) ; jeu de cas d'exemple, non comparable à v0.1 |
| v0.1 | 24/11/2026 | outils d'exemple remplacés par `decrire_schema` et `executer_requete` ; `outils/lecture.py` (trois verrous) ; 21 tests ; 10 cas AURA avec `valeurs`/`tolerance` ; agent et permissions réécrits ; schéma compact ; modèle `deepseek-v4.1-flash` via OpenCode Go (Groq gratuit abandonné) ; évaluation cadencée `--tpm` et reprise des 429 | passer du jeu d'exemple au sujet AURA et rendre chaque chiffre traçable | v0 non comparable → **10/10** (k=3, 80 598 jetons) | — |
| v0.2 | 08/12/2026 | évaluateur sans lecture de `.env`, sans suppression globale de `sortie/`, et création du dossier de résultats ; tests ciblés ajoutés | respecter la frontière des secrets et préserver les sorties de l'utilisateur | **10/10** (v0.1) → non mesuré (mot de passe OpenCode absent de l'environnement) | évaluation modèle non exécutée |
| v0.3 | 08/12/2026 | cas avec `citation_requise` : identifiant vérifié dans le journal et SELECT rejoué en lecture seule pour valider les valeurs attendues ; tests d'identifiant absent, valeur non justifiée et journal invalide | garantir le lien entre le chiffre annoncé, la requête citée et la base | **10/10** (v0.1) → non mesuré (mot de passe OpenCode absent de l'environnement) | évaluation modèle non exécutée |
| v0.4 | 08/12/2026 | jeu d'évaluation porté à 20 cas G4 ; ajout de `evals/reference.py` pour recalculer les références et de cas d'injection utilisateur / année sans données | élargir les preuves backend sans valeurs de référence inventées | **10/10** (v0.1) → non mesuré (mot de passe OpenCode absent de l'environnement) | évaluation modèle non exécutée |
