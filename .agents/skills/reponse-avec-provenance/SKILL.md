---
name: reponse-avec-provenance
description: Rédiger une réponse française concise dont les chiffres sont validés par les résultats et les identifiants de requête AURA.
---

# Réponse avec provenance

1. Base tout chiffre commercial actuel sur un résultat de `executer_requete`, jamais sur la
   mémoire, une supposition ou un calcul mental.
2. Pour toute réponse contenant un nombre, prépare le texte final et appelle `rediger_reponse` avec
   chaque valeur chiffrée et le `requete_id` qui la justifie. Les années de contexte peuvent rester
   dans le texte sans être présentées comme des résultats de la base.
3. Si `rediger_reponse` renvoie une erreur, corrige la requête ou la réponse, ou indique que la
   valeur n'est pas disponible. Ne contourne pas la validation.
4. Après validation, reprends exactement le texte validé et les `requete_id` fournis; n'ajoute
   aucun chiffre ni affirmation chiffrée.
5. Réponds en français, brièvement, avec les unités utiles. Distingue clairement une donnée absente
   d'une valeur nulle et ne transforme pas une corrélation en recommandation.
