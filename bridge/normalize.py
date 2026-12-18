"""Normalisation : noms, dates, montants, catégories.

Chaque fonction retourne la valeur normalisée ; le moteur de
synchronisation consigne les transformations appliquées pour garder
la traçabilité de chaque enregistrement.
"""
import re
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation

MOIS_FR = {
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10,
    "novembre": 11, "decembre": 12,
}


def plier(texte):
    """Minuscules, accents retirés, espaces et ponctuation homogénéisés."""
    if texte is None:
        return ""
    texte = unicodedata.normalize("NFKD", str(texte))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = texte.lower()
    texte = re.sub(r"[^a-z0-9]+", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def parse_date(valeur):
    """Normalise une date vers ISO (YYYY-MM-DD). None si illisible."""
    if valeur is None:
        return None
    s = str(valeur).strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    m = re.match(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})$", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    m = re.match(r"^(\d{1,2})\s+([a-zéû]+)\s+(\d{4})$", plier(s))
    if m and m.group(2) in MOIS_FR:
        try:
            return date(int(m.group(3)), MOIS_FR[m.group(2)],
                        int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def parse_montant(valeur):
    """Retourne (centimes:int, devise:str) ou (None, None).

    Accepte : '1 250,00 €', '1250.00', '1 250,00 EUR', nombres JSON.
    Les centimes sont des entiers : aucune erreur d'arrondi binaire.
    """
    if valeur is None or valeur == "":
        return None, None
    if isinstance(valeur, (int, float)):
        return int(round(Decimal(str(valeur)) * 100)), "EUR"
    s = str(valeur).strip()
    devise = "EUR"
    if "$" in s:
        devise = "USD"
    s = s.replace("€", " ").replace("EUR", " ").replace("$", " ")
    s = s.replace("\u202f", "").replace(" ", "").replace("\xa0", "")
    if "," in s and "." in s:
        # 1.250,00 (format européen complet)
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return int((Decimal(s) * 100).to_integral_value()), devise
    except InvalidOperation:
        return None, None


CATEGORIES = {
    "musique": "Musique", "theatre": "Théâtre", "danse": "Danse",
    "arts visuels": "Arts visuels", "cirque": "Cirque",
    "cinema": "Cinéma", "litterature": "Littérature",
    "arts numeriques": "Arts numériques", "jeune public": "Jeune public",
}


def normaliser_categorie(valeur):
    if valeur is None:
        return None
    return CATEGORIES.get(plier(valeur), str(valeur).strip() or None)
