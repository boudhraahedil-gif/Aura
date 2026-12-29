# Interface web AURA

## Lancer le projet complet

Depuis la racine du dépôt, démarrez l'ensemble de la pile (LiteLLM, PostgreSQL/Hindsight, frontend
PWA et API AURA) avec une seule commande :

```bash
./scripts/demarrer-app.sh
```

Ouvrez `http://127.0.0.1:8000`, créez un compte puis utilisez le lien de vérification affiché en
mode local. Connectez-vous avec votre adresse e-mail et votre mot de passe. Le frontend n’accède
jamais directement à OpenCode : le backend AURA authentifie le cookie de session et démarre un
processus OpenCode privé par compte. Il vérifie LiteLLM, Hindsight et l'API avant d'annoncer que le
service est prêt. Les identifiants OpenCode ne sont jamais transmis au navigateur.

La vérification affichée dans le navigateur n’est permise que lorsque le backend écoute sur
`localhost`. Pour envoyer de vrais e-mails, désactivez `AURA_AUTH_DEV_MODE` et configurez
`AURA_SMTP_HOST`, `AURA_SMTP_PORT`, `AURA_SMTP_USERNAME`, `AURA_SMTP_PASSWORD` et `AURA_SMTP_FROM`
dans l’environnement du serveur. Pour un déploiement HTTPS, définissez également
`AURA_COOKIE_SECURE=true` et l’origine web autorisée.

La PWA précache uniquement l'interface et ses assets statiques; `/api` et `/auth` restent en ligne
et ne sont pas mis en cache. Installez AURA depuis le bouton **Installer AURA** lorsqu'il est proposé,
ou via le menu d'installation du navigateur.

## Vérifier le frontend

```bash
npm test
npm run build
npm run lint
```

Le backend AURA relaie l’API HTTP OpenCode privée de l’utilisateur authentifié : le frontend crée
une session, envoie les questions, actualise les messages et présente les demandes d’autorisation
sans contourner les permissions configurées.

## Ressource

- [Generative UI — Google Cloud](https://cloud.google.com/discover/generative-ui)
