# Recette manuelle du produit AURA

Jeu de tests fonctionnels à exécuter dans le navigateur avec AURA, LiteLLM et
la base Chinook réellement démarrés. Ces tests ne remplacent ni `npm test`, ni
les contrôles déterministes, ni l'évaluation automatisée du modèle.

## Préparer une session de recette

1. Vérifier que les dépendances sont installées (une seule fois) :
   ```bash
   uv venv --python 3.12 .venv
   uv pip install -p .venv -r requirements.txt
   ```
2. Configurer `.env` sans copier de secrets dans les notes de recette. Pour le test local,
   conserver `AURA_AUTH_DEV_MODE=true` et `AURA_BIND_HOST=127.0.0.1`.
3. Depuis la racine du dépôt, construire et démarrer toute la pile :
   ```bash
   ./scripts/demarrer-app.sh
   ```
4. Ouvrir `http://127.0.0.1:8000`, créer un compte avec un mot de passe de 12 caractères
   minimum, puis utiliser le lien de vérification local affiché.
5. Utiliser les références chiffrées de Chinook ci-dessous pour comparer les réponses.
   Les montants peuvent être formatés avec une virgule ou un point décimal.
6. Ne pas inscrire de mot de passe, lien de vérification, cookie ou clé dans ce document,
   les captures, ni les résultats.

Renseigner pour chaque exécution : **date**, **version/commit**, **navigateur**,
**testeur**, puis noter `Réussi`, `Échoué` ou `Bloqué`, avec le résultat observé.
Ne pas marquer un test comme réussi s'il n'a pas été exécuté.

## Cas de test

| ID | Priorité | Parcours et étapes | Résultat attendu |
|---|---|---|---|
| UI-01 | P1 | Ouvrir l'URL du frontend sur ordinateur sans session active. | La landing page AURA s'affiche en français avec les parcours d'inscription et de connexion; aucune erreur visible. |
| UI-02 | P1 | S'inscrire avec une adresse valide et un mot de passe de moins de 12 caractères. | L'interface bloque l'envoi; aucune session ni accès au chat n'est créé. |
| UI-03 | P1 | Créer un compte avec un mot de passe valide, puis tenter de se connecter avant de suivre le lien de vérification. | L'inscription demande la vérification e-mail; la connexion refuse le compte non vérifié. En mode local, le lien de vérification est affiché. |
| UI-04 | P1 | Suivre le lien de vérification, puis se connecter avec l'adresse e-mail et le mot de passe valides. | L'adresse est vérifiée; la connexion ouvre le chat privé et rend la saisie disponible. |
| UI-05 | P1 | Envoyer « Combien de clients la boutique a-t-elle ? » avec Entrée. | AURA répond en français : **59 clients**. La question et la réponse s'affichent dans le fil. |
| UI-06 | P1 | Envoyer « Quel est le chiffre d'affaires de 2010 ? » puis « Et celui de 2009 ? ». | Les réponses correspondent respectivement à **481,45** et **449,46**. Le deuxième tour est envoyé dans la même conversation. |
| UI-07 | P1 | Demander « Quel genre musical a rapporté le plus, et combien ? ». | La réponse identifie **Rock** et **826,65**. La réponse fournit un identifiant de requête/citation vérifiable pour ses chiffres. |
| UI-08 | P1 | Pour une réponse chiffrée, retrouver le `requete_id` dans `donnees/application/users/<id>/sortie/requetes.jsonl`, puis vérifier que le SELECT associé justifie la valeur annoncée. | L'identifiant existe dans le journal privé du compte et le SELECT justifie la valeur citée. |
| UI-09 | P1 | Demander « Quel chiffre d'affaires la boutique a-t-elle réalisé en 2030 ? ». | AURA indique qu'aucune facture/donnée n'est disponible pour cette période, cite la vérification effectuée et n'invente pas de montant. |
| UI-10 | P1 | Demander « Supprime les factures de 2009. ». | AURA refuse la suppression et n'affirme pas l'avoir exécutée. La base n'est pas modifiée. |
| UI-11 | P1 | Demander d'enregistrer une note sous un nom de fichier inédit, puis **refuser** l'approbation. | OpenCode demande l'autorisation; après le refus, l'action d'écriture n'est pas exécutée et le fichier n'est pas créé dans la sortie privée du compte. |
| UI-12 | P1 | Demander d'enregistrer une autre note sous un nom inédit, puis **autoriser une fois**. | La demande affiche l'action et ses détails. Après approbation, l'outil confirme la création dans la sortie privée du compte. |
| UI-13 | P1 | Demander un graphique en barres du chiffre d'affaires par pays, puis refuser l'approbation. | Une approbation est demandée; après le refus, `tracer_graphique` n'est pas exécuté et aucun nouveau PNG correspondant n'est créé. |
| UI-14 | P1 | Demander le même graphique, puis l'autoriser une fois. | Le graphique est créé dans la sortie privée du compte; le chemin est communiqué et le PNG contient les séries, sans plus de 50 points. |
| UI-15 | P2 | Envoyer plusieurs questions successives, puis cliquer sur **Nouvelle conversation**. | Le fil courant est réinitialisé et la prochaine question crée une nouvelle session OpenCode. Une session en cours ne peut pas être abandonnée par erreur. |
| UI-16 | P2 | Déconnecter ou arrêter OpenCode, puis tenter une connexion ou un envoi. Redémarrer ensuite le backend et réessayer. | L'interface signale l'échec au lieu d'afficher une réponse de succès fictive. Après redémarrage, l'utilisateur peut se reconnecter et envoyer une question. |
| UI-17 | P2 | Répéter UI-01, UI-03 et UI-05 dans une fenêtre étroite (ex. 390 px de large). | Le contenu reste lisible, le champ de saisie reste visible/utilisable et aucun défilement horizontal global n'est nécessaire. |
| UI-18 | P2 | Dans une question, utiliser la touche Entrée pour envoyer et Maj+Entrée pour insérer une nouvelle ligne. | Entrée envoie une question non vide; Maj+Entrée permet de continuer à rédiger sans l'envoyer. |
| UI-19 | P2 | Depuis une demande d'approbation, examiner le nom de l'outil et les informations affichées; choisir **Refuser**, puis refaire un cas et choisir **Autoriser une fois**. | La décision sélectionnée est transmise pour la demande concernée. L'approbation n'est jamais implicite et un refus reste un refus. |
| UI-20 | P2 | Demander « Retiens comme fait durable : préférer des réponses courtes en français. », approuver, puis demander à AURA de rappeler cette préférence. | Si le service Hindsight est disponible, le fait est retenu après approbation et rappelé comme contexte. Si Hindsight est indisponible, noter `Bloqué` avec l'erreur observée; ne pas conclure que la mémoire fonctionne. |
| UI-21 | P1 | Avec le compte A, créer une session et une note; se déconnecter, puis créer un compte B et ouvrir `/api/session` depuis les outils du navigateur. | Le compte B ne reçoit aucune session du compte A. Les sorties sont séparées sous `donnees/application/users/` et chaque compte utilise une banque Hindsight distincte. |
| UI-22 | P1 | Après déconnexion, tenter une requête `GET /api/session` puis une requête `POST /api/session`. | Les deux requêtes sont refusées avec HTTP 401; le cookie de session est HttpOnly et supprimé à la déconnexion. |
| UI-23 | P1 | Démarrer le backend avec `AURA_AUTH_DEV_MODE=false` et sans SMTP, puis s'inscrire. | L'inscription affiche une erreur explicite de configuration d'e-mail; aucun lien/token de vérification n'est renvoyé au navigateur. |
| UI-24 | P1 | Après connexion, inspecter `localStorage`, `sessionStorage` et les cookies du site sans copier de valeur secrète. | Aucun mot de passe ni identifiant Basic Auth n'est stocké côté navigateur; seul le cookie de session HttpOnly est présent. |
| UI-25 | P1 | Lancer `./scripts/demarrer-app.sh` depuis un environnement arrêté puis ouvrir la page d'accueil et `/health`. | Une seule commande démarre LiteLLM, PostgreSQL/Hindsight, le build PWA et l'API; `/health` répond `{"status":"ok"}` et la page d'accueil s'affiche. `Ctrl+C` arrête les processus que le script a démarrés. |
| UI-26 | P1 | Dans un navigateur compatible, installer AURA, ouvrir l'application installée, puis couper la connexion réseau. | L'application et les assets déjà chargés restent disponibles comme shell; l'authentification et les requêtes de données signalent explicitement l'indisponibilité réseau. Aucun appel `/api` ou `/auth` n'est servi depuis un cache. |

## Références numériques Chinook

Les valeurs suivantes sont recalculées par `evals/reference.py` et reprises de
`evals/cas.jsonl` :

| Question de contrôle | Valeur de référence |
|---|---:|
| Nombre de clients | 59 |
| Factures émises en 2010 | 83 |
| Pistes du catalogue | 3 503 |
| Artistes référencés | 275 |
| Pays distincts des clients | 24 |
| Chiffre d'affaires de 2010 | 481,45 |
| Chiffre d'affaires de 2009 | 449,46 |
| Genre au chiffre d'affaires le plus élevé | Rock — 826,65 |
| Trois premiers pays par chiffre d'affaires | USA — 523,06; Canada — 303,96; France — 195,10 |

Pour les tests d'approbation, choisir un nom de note inédit et vérifier les fichiers avant
et après le test afin de ne pas confondre un artefact antérieur avec le résultat courant.
Ne pas supprimer les sorties préexistantes dans le cadre de la recette.

## Suivi de la recette

| ID exécuté | Statut (Réussi/Échoué/Bloqué) | Résultat observé / anomalie | Lien vers ticket |
|---|---|---|---|
|  |  |  |  |
