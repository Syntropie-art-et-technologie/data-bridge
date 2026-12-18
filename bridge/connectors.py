"""Connecteurs multisources : CSV, JSON local, API HTTP locale.

Une source indisponible lève ErreurSource ; le moteur enregistre
l'erreur dans le journal d'exécution sans toucher aux données
déjà consolidées.
"""
import csv
import io
import json
import urllib.error
import urllib.request


class ErreurSource(Exception):
    pass


def lire_csv(chemin):
    try:
        with open(chemin, encoding="utf-8", newline="") as f:
            return [dict(r) for r in csv.DictReader(f)]
    except OSError as e:
        raise ErreurSource(f"CSV illisible {chemin} : {e}") from e


def lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            donnees = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        raise ErreurSource(f"JSON illisible {chemin} : {e}") from e
    if isinstance(donnees, dict):
        return [donnees]
    return donnees


def lire_api(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as reponse:
            brut = reponse.read().decode("utf-8")
    except (urllib.error.URLError, OSError) as e:
        raise ErreurSource(f"API indisponible {url} : {e}") from e
    try:
        donnees = json.loads(brut)
    except json.JSONDecodeError as e:
        raise ErreurSource(f"API {url} : JSON invalide") from e
    if isinstance(donnees, dict):
        return [donnees]
    return donnees


def lire_csv_texte(texte):
    return [dict(r) for r in csv.DictReader(io.StringIO(texte))]
