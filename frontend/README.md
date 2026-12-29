# Interface web AURA

## Lancer le projet complet

Depuis la racine du dépôt, démarrez le backend de l’application :

```bash
./scripts/demarrer-app.sh
```

Dans un second terminal, lancez Vite :

```bash
cd frontend
npm install
npm run dev
```

Ouvrez `http://localhost:5173`, créez un compte puis utilisez le lien de vérification affiché en
mode local. Connectez-vous avec votre adresse e-mail et votre mot de passe. Le frontend n’accède
jamais directement à OpenCode : Vite relaie `/auth` et `/api` vers le backend AURA, qui authentifie
le cookie de session et démarre un processus OpenCode privé par compte.

Pour une autre adresse du backend, définissez `AURA_API_URL` avant `npm run dev`. Les identifiants
OpenCode et le mot de passe de session ne sont jamais transmis au navigateur ni enregistrés dans son
stockage local.

La vérification affichée dans le navigateur n’est permise que lorsque le backend écoute sur
`localhost`. Pour envoyer de vrais e-mails, désactivez `AURA_AUTH_DEV_MODE` et configurez
`AURA_SMTP_HOST`, `AURA_SMTP_PORT`, `AURA_SMTP_USERNAME`, `AURA_SMTP_PASSWORD` et `AURA_SMTP_FROM`
dans l’environnement du serveur. Pour un déploiement HTTPS, définissez également
`AURA_COOKIE_SECURE=true` et l’origine web autorisée.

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
