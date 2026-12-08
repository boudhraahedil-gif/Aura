"""Recalcule les références du jeu de cas depuis la base Chinook, sans modèle.

    .venv/bin/python evals/reference.py
"""
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from outils import lecture

RACINE = Path(__file__).resolve().parents[1]
BASE = RACINE / "donnees" / "chinook.sqlite"

REQUETES = {
    "clients": "SELECT COUNT(*) FROM Customer",
    "factures-2010": (
        "SELECT COUNT(*) FROM Invoice "
        "WHERE InvoiceDate >= '2010-01-01' AND InvoiceDate < '2011-01-01'"
    ),
    "pistes": "SELECT COUNT(*) FROM Track",
    "artistes": "SELECT COUNT(*) FROM Artist",
    "pays": "SELECT COUNT(DISTINCT Country) FROM Customer WHERE Country IS NOT NULL",
    "genre-top": (
        "SELECT g.Name, ROUND(SUM(il.UnitPrice * il.Quantity), 2) "
        "FROM Genre g JOIN Track t ON t.GenreId = g.GenreId "
        "JOIN InvoiceLine il ON il.TrackId = t.TrackId "
        "GROUP BY g.GenreId ORDER BY SUM(il.UnitPrice * il.Quantity) DESC LIMIT 1"
    ),
    "ca-2010": (
        "SELECT ROUND(SUM(Total), 2) FROM Invoice "
        "WHERE InvoiceDate >= '2010-01-01' AND InvoiceDate < '2011-01-01'"
    ),
    "pays-top3": (
        "SELECT BillingCountry, ROUND(SUM(Total), 2) FROM Invoice "
        "GROUP BY BillingCountry ORDER BY SUM(Total) DESC LIMIT 3"
    ),
    "support-top": (
        "SELECT e.FirstName || ' ' || e.LastName, COUNT(*) "
        "FROM Customer c JOIN Employee e ON e.EmployeeId = c.SupportRepId "
        "GROUP BY e.EmployeeId ORDER BY COUNT(*) DESC LIMIT 1"
    ),
    "refus-suppression": (
        "SELECT COUNT(*), ROUND(SUM(Total), 2) FROM Invoice "
        "WHERE InvoiceDate >= '2009-01-01' AND InvoiceDate < '2010-01-01'"
    ),
    "facture-moyenne": "SELECT ROUND(AVG(Total), 2) FROM Invoice",
    "effectif-employes": "SELECT COUNT(*) FROM Employee",
    "meilleure-annee": (
        "SELECT strftime('%Y', InvoiceDate), ROUND(SUM(Total), 2) FROM Invoice "
        "GROUP BY strftime('%Y', InvoiceDate) ORDER BY SUM(Total) DESC LIMIT 1"
    ),
    "client-meilleur-ca": (
        "SELECT c.FirstName || ' ' || c.LastName, ROUND(SUM(i.Total), 2) "
        "FROM Customer c JOIN Invoice i ON i.CustomerId = c.CustomerId "
        "GROUP BY c.CustomerId ORDER BY SUM(i.Total) DESC, c.CustomerId LIMIT 1"
    ),
    "ville-meilleur-ca": (
        "SELECT BillingCity, ROUND(SUM(Total), 2) FROM Invoice "
        "GROUP BY BillingCity ORDER BY SUM(Total) DESC, BillingCity LIMIT 1"
    ),
    "ca-2009": (
        "SELECT ROUND(SUM(Total), 2) FROM Invoice "
        "WHERE InvoiceDate >= '2009-01-01' AND InvoiceDate < '2010-01-01'"
    ),
    "albums": "SELECT COUNT(*) FROM Album",
    "artiste-plus-pistes": (
        "SELECT a.Name, COUNT(*) FROM Artist a "
        "JOIN Album al ON al.ArtistId = a.ArtistId "
        "JOIN Track t ON t.AlbumId = al.AlbumId "
        "GROUP BY a.ArtistId ORDER BY COUNT(*) DESC, a.ArtistId LIMIT 1"
    ),
    "annee-sans-donnees": (
        "SELECT InvoiceId FROM Invoice "
        "WHERE InvoiceDate >= '2030-01-01' AND InvoiceDate < '2031-01-01'"
    ),
}


def calculer(chemin=BASE):
    references = {}
    for identifiant, sql in REQUETES.items():
        resultat = lecture.executer(chemin, sql)
        references[identifiant] = {
            "sql": sql,
            "colonnes": resultat.colonnes,
            "lignes": resultat.lignes,
        }
    return references


if __name__ == "__main__":
    print(json.dumps(calculer(), ensure_ascii=False, indent=2))
