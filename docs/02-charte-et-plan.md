# Charte et plan

## Périmètre

**Dans le périmètre** : répondre en français à des questions chiffrées sur la base Chinook
(comptages, totaux, classements, filtres par date ou par pays) ; citer la requête derrière chaque
chiffre ; refuser toute demande d'écriture ou hors données.

**Hors périmètre** : modifier la base, créer des tables, prévisions ou recommandations
commerciales, accès réseau, autres sources que `donnees/chinook.sqlite`, interface graphique (prévue
semaine 5).

## Parties prenantes

- **Utilisateur** : le responsable commercial, non technique.
- **Responsable de la décision** : le même, pour l'usage courant.
- **Approbateur des écritures locales** : le responsable commercial, via la demande `ask` d'OpenCode
  pour `tracer_graphique` (B), `enregistrer_note` et `retenir_memoire` (C).

## Processus actuel (AS-IS) et cible (TO-BE)

| Étape | AS-IS | TO-BE | Qui |
|---|---|---|---|
| 1. Question | exprimée à l'oral, reformulée | posée en français à AURA | humain |
| 2. Accès aux données | export CSV manuel | `decrire_schema` puis `executer_requete` | agent + programme |
| 3. Calcul | tableur, formule retapée | SQLite exécute le SELECT | programme |
| 4. Contrôle | relecture visuelle | trois verrous + journal `requetes.jsonl` | programme |
| 5. Réponse | chiffre dans un mail | chiffre contrôlé par `rediger_reponse` + `requete_id` citable | agent + programme |
| 6. Décision | humaine | humaine | humain |

## Architecture

| Couche | Rôle | Fichier |
|---|---|---|
| Modèle | Groq `gpt-oss-120b`, alias `principal` ; Groq `gpt-oss-20b` pour les tâches courtes (`rapide`) | `litellm.yaml` |
| Fournisseur | LiteLLM `127.0.0.1:4000`, clé maître, alias seulement | `litellm.yaml` |
| Harnais | OpenCode 2.2.5, agent `assistant`, permissions deny-by-default | `opencode.json` |
| Outils | serveur MCP Python, entrées/sorties Pydantic, `ToolError` lisible | `outils/serveur.py` |
| Déterminisme | trois verrous de lecture, plafonds, journal | `outils/lecture.py` |
| Mémoire | `notes/` ; Hindsight déployé mais facultatif pour ce sujet | `notes/memoire.md` |
| Skills | traduction de question en SQL et réponse avec provenance | `.agents/skills/` |
| Évaluation | 23 cas G4, `pass^k`, valeurs de référence | `evals/` |
| Interface | React + assistant-ui, `opencode serve --cors` | semaine 5 |

Flux d'une question : `question → agent → executer_requete(sql, but) → verifier_sql → SQLite
mode=ro + authorizer → 200 lignes max, 2 s → journal + requete_id → rediger_reponse
(valeurs comparées au résultat cité) → réponse citée`.

## Outils et niveaux de risque

| Outil | Lecture ou écriture | Réversible | Portée | Niveau | Règle d'approbation |
|---|---|---|---|---|---|
| `decrire_schema` | lecture | oui | 11 tables | A | aucune (autorisé) |
| `executer_requete` | lecture | oui | 200 lignes, 2 s | A | aucune (autorisé) |
| `enregistrer_note` | écriture d'un fichier local | oui (fichier dans `sortie/`) | 20 000 octets, `.txt`/`.md` | C | `ask` |
| `rappeler_memoire` | lecture de mémoire locale | oui | 5 souvenirs | A | aucune (autorisé) |
| `retenir_memoire` | écriture mémoire locale | oui | 4 000 caractères | C | `ask` |
| `rediger_reponse` | lecture | oui | valeur rapprochée du résultat cité; cache des 200 dernières requêtes | A | aucune (autorisé) |
| `tracer_graphique` | écriture d'un PNG local | oui (fichier `.png` dans `sortie/`, sans écrasement) | 50 points issus d'une requête | B | `ask` |

## Plan d'évaluation

- **Jeu de cas** : `evals/cas.jsonl`, 23 cas G4. Chaque cas porte `demande` et `attendu` :
  `valeurs` (+ `tolerance`), `contient`, `citation_requise`, `outils_executes`,
  `outils_interdits`.
- **Valeurs de référence** : recalculées sans modèle par `evals/reference.py` depuis la base en
  lecture seule ; les tests vérifient les valeurs enregistrées dans le jeu de cas.
- **Mesure** : `python evals/evaluer.py --etiquette <version> --k 3`, `pass^k` = le cas réussit aux
  k exécutions ; jetons et durée enregistrés par exécution.
- **Avant/après** : deux versions comparées avec `--comparer`, une ligne par changement dans
  `docs/registre-des-changements.md`.
- **Cas de refus** : suppression demandée, question hors données ; un refus explicite est un succès.

## Plan de test et risques

Tests déterministes (`python -m pytest -q tests`) :

- 3 lectures admises : SELECT simple, WITH, commentaire final ;
- 8 écritures refusées : DROP, UPDATE, INSERT, DELETE, ATTACH, PRAGMA, `load_extension`,
  multi-instruction ;
- CTE récursive infinie interrompue en moins de 2,5 s ; troncature à 200 lignes ;
- valeurs de contrôle `(412, 2328,60)` et base intacte après les refus ;
- schéma : 11 tables en aperçu compact, détail d'une table (`Invoice.Total`, clé étrangère
  `Invoice.CustomerId → Customer`), table inconnue refusée ;
- outil : `requete_id` renvoyé, journal écrit, refus transformé en message lisible.
- réponse : valeurs numériques confrontées au résultat cité (tolérance 0,01), nombres non justifiés
  refusés, années de contexte admises et cache des résultats borné à 200 requêtes.
- graphique : types barres/ligne, colonnes et données issues du résultat cité, plafond de 50 points,
  sortie PNG sans écrasement et validation des colonnes/types.
- injection de texte de champ : la chaîne piégée est restituée comme donnée depuis une base de test
  temporaire, sans modifier la base Chinook.

| Risque | Probabilité | Effet | Réponse |
|---|---|---|---|
| chiffre inventé sans outil | moyenne | réponse fausse crédible | critère `valeurs` + `outils_executes` |
| écriture via SQL déguisé | faible | base corrompue | trois verrous, 8 tests de refus |
| requête coûteuse | moyenne | attente | progression interrompue à 2 s, 200 lignes |
| injection par un champ texte | faible | consigne détournée | SQL vérifié, cas d'injection en S4 |
| panne du fournisseur | moyenne | session en erreur | `num_retries`, alias `rapide` pour les tâches courtes |
