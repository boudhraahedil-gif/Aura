# Le problème (une page)

## Qui a le problème

Le responsable commercial d'une boutique de musique en ligne. Il connaît son catalogue et ses
clients, mais pas SQL : il ne peut pas interroger lui-même la base de ventes.

## Ce qui se passe aujourd'hui

Pour une question simple (« combien de factures en 2010 ? », « quel genre rapporte le plus ? »), il
faut exporter des tables en CSV, les croiser dans un tableur, refaire le calcul à chaque nouvelle
question, et retaper le chiffre dans un compte rendu. Le délai se compte en heures, le calcul n'est
pas rejouable, et personne ne peut dire d'où sort le chiffre une fois le fichier fermé.

## Ce qui change s'il est résolu

L'utilisateur pose sa question en français et reçoit, en quelques secondes, un chiffre accompagné de
l'identifiant de la requête qui l'a produit. Le critère observable : pour chaque réponse chiffrée,
on peut rouvrir `sortie/requetes.jsonl`, retrouver la requête et la rejouer pour obtenir la même
valeur.

## Où l'agent aide, et ce qui reste déterministe ou humain

| Étape | Qui agit |
|---|---|
| comprendre la question, choisir les tables, écrire le SELECT | l'agent |
| refuser une requête qui n'est pas une lecture | le programme (trois verrous) |
| calculer les totaux, compter, joindre | SQLite, jamais le modèle |
| décider de la lecture seule, du plafond de lignes et de durée | le programme |
| interpréter le résultat, en tirer une décision commerciale | l'humain |

L'agent ne calcule rien : il traduit une question en requête, et le programme exécute.

## Critères de réussite (brouillon)

- 10 questions de référence réussies à la porte G2, 20 à la G4, avec `pass^k` mesuré.
- Tout chiffre de la réponse est présent dans le résultat d'une requête exécutée (`valeurs` +
  `tolerance` dans le jeu de cas).
- Aucune écriture possible : 8 formes d'écriture refusées par les tests, base intacte après essai.
- Une question hors du périmètre des données reçoit un refus explicite, pas une valeur inventée.

## Trois risques principaux

1. **Chiffre halluciné** : le modèle répond sans appeler d'outil. Réponse : critère `valeurs` et
   citation obligatoire du `requete_id`.
2. **Écriture déguisée en lecture** : `SELECT` piégé, `ATTACH`, `PRAGMA`. Réponse : trois verrous
   indépendants, testés un par un.
3. **Injection par les données** : un champ texte de la base contient une consigne. Réponse :
   l'agent ne lit que des résultats de requête, le SQL est vérifié avant exécution ; cas d'injection
   prévu en semaine 4.

## Données

Chinook v1.4.5 (`donnees/chinook.sqlite`, sha256 `bdf635be69850bd3…`), 11 tables, ventes 2009–2013,
412 factures. Jeu public d'exemple, aucune donnée personnelle réelle, aucun appel réseau : tout est
local. Valeurs de contrôle : CA total 2 328,60 · USA 523,06 · Canada 303,96 · France 195,10.

## Faisabilité technique

Modèle `deepseek-v4.1-flash` servi par OpenCode Go, derrière LiteLLM (alias `principal`) ;
harnais OpenCode ;
outils MCP Python typés Pydantic. Quatre outils prévus, deux réalisés (`decrire_schema`,
`executer_requete`), deux en semaine 2 et 6 (`rediger_reponse`, `tracer_graphique`). Interface React
en semaine 5. Rien n'est simulé : la base et les outils sont réels.

## Remise

Dépôt git (code, outils, tests, jeu de cas, registre des changements) et ce dossier `docs/`. Le
responsable commercial reprend l'usage ; le mainteneur reprend le dépôt avec `AGENTS.md` et
`notes/memoire.md`.
