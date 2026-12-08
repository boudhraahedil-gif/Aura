---
name: question-vers-sql
description: Transformer une question commerciale Chinook en une requête SELECT minimale, sûre et adaptée aux jointures validées du projet.
---

# Question vers SQL

1. Identifie la mesure, la dimension et les filtres demandés. Distingue le pays du client
   (`Customer.Country`) du pays de facturation (`Invoice.BillingCountry`).
2. Écris une seule requête `SELECT` par question. Sélectionne uniquement les colonnes utiles et
   fais les comptages, sommes, moyennes, regroupements et tris dans SQL.
3. Utilise `decrire_schema` uniquement si un nom de colonne ou une relation est incertain, puis
   exécute la requête avec `executer_requete`. Ne complète jamais une requête en inventant une
   valeur ou une relation.
4. Réduis le résultat avec un filtre, un `GROUP BY`, un `ORDER BY` et/ou un `LIMIT` adaptés; garde
   le résultat sous les limites de l'outil et ne demande pas plus de 50 lignes pour un graphique.
5. Si la requête est refusée, corrige-la d'après le message `ToolError`. Ne contourne jamais les
   verrous de lecture seule.

## Jointures Chinook validées

- Facture ↔ lignes : `Invoice.InvoiceId = InvoiceLine.InvoiceId`.
- Ligne ↔ piste : `InvoiceLine.TrackId = Track.TrackId`.
- Piste ↔ album ↔ artiste : `Track.AlbumId = Album.AlbumId`, puis
  `Album.ArtistId = Artist.ArtistId`.
- Piste ↔ genre : `Track.GenreId = Genre.GenreId`.
- Facture ↔ client : `Invoice.CustomerId = Customer.CustomerId`.
- Client ↔ employé responsable : `Customer.SupportRepId = Employee.EmployeeId`.

Pour le chiffre d'affaires au niveau facture, utilise `Invoice.Total`. Pour une analyse au niveau
des pistes, calcule `SUM(InvoiceLine.UnitPrice * InvoiceLine.Quantity)` et joins les tables
nécessaires à la dimension demandée. La période Chinook documentée couvre 2009–2013; applique le
filtre au champ de date pertinent, généralement `Invoice.InvoiceDate`.
