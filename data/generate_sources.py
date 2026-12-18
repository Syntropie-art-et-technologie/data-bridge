#!/usr/bin/env python3
"""Génère les cinq sources fictives de La Traverse des Brumes.

Volumes (spec §3.5) : billetterie 3 000, partenaires 250,
comptabilité 600, programmation 120, newsletter 1 500 — soit
5 470 enregistrements sources, avec des incohérences volontaires :
formats de dates et de montants mélangés, noms accentués ou en
majuscules, doublons, champs vides, références invalides.
"""
import csv
import json
import os
import random
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
SOURCES = os.path.join(ICI, "sources")
rng = random.Random(2027)

PREFIXES = ["Théâtre", "Musée", "Centre", "Festival", "Compagnie",
            "Galerie", "Association", "Maison", "Espace", "Collectif"]
NOMS_LIEUX = ["des Brumes", "du Levant", "des Ondes", "du Parc",
              "des Forges", "du Canal", "des Aubes", "du Moulin",
              "des Résonances", "du Verger", "des Marées", "du Sillon",
              "des Cimes", "du Rivage", "des Ateliers", "du Phare",
              "des Jardins", "du Pont", "des Sources", "du Territoire"]
VILLES = ["Lyon", "Nantes", "Lille", "Bordeaux", "Rennes", "Grenoble",
          "Marseille", "Toulouse", "Strasbourg", "Montreuil", "Pantin",
          "Saint-Denis", "Arles", "Brest", "Clermont-Ferrand"]
CATEGORIES = ["Musique", "Théâtre", "Danse", "Arts visuels", "Cirque",
              "Cinéma", "Littérature", "Arts numériques", "Jeune public"]


def variante(nom):
    """Variante réaliste d'un nom : majuscules sans accents, ou inchangé."""
    choix = rng.random()
    if choix < 0.25:
        plat = unicodedata.normalize("NFKD", nom)
        plat = "".join(c for c in plat if not unicodedata.combining(c))
        return plat.upper()
    if choix < 0.35:
        return nom.lower()
    return nom


def date_melangee(iso):
    a, m, j = iso.split("-")
    choix = rng.random()
    if choix < 0.4:
        return iso
    if choix < 0.7:
        return f"{j}/{m}/{a}"
    return f"{j}.{m}.{a}"


def montant_melange(centimes):
    euros = centimes / 100
    choix = rng.random()
    if choix < 0.35:
        return f"{euros:,.2f}".replace(",", " ").replace(".", ",") + " €"
    if choix < 0.6:
        return f"{euros:.2f}"
    return round(euros, 2)


def main():
    os.makedirs(SOURCES, exist_ok=True)
    # --- partenaires (référentiel des organisations) ------------------
    partenaires = []
    noms_utilises = set()
    for i in range(1, 251):
        while True:
            nom = (f"{rng.choice(PREFIXES)} {rng.choice(NOMS_LIEUX)} "
                   f"{rng.choice(VILLES)}")
            if nom not in noms_utilises:
                noms_utilises.add(nom)
                break
        partenaires.append({
            "code": f"ORG-{i:03d}",
            "nom": nom,
            "ville": rng.choice(VILLES),
            "type": rng.choice(["lieu", "compagnie", "réseau", "collectif"]),
        })
    with open(os.path.join(SOURCES, "partenaires.json"), "w",
              encoding="utf-8") as f:
        json.dump(partenaires, f, ensure_ascii=False, indent=1)

    # --- programmation -------------------------------------------------
    evenements = []
    for i in range(1, 121):
        lieu = rng.choice(partenaires)["nom"]
        mois = rng.randint(1, 12)
        evenements.append({
            "ref": f"EV-{i:03d}",
            "titre": f"Événement Traverse n° {i}",
            "lieu": lieu,
            "date_debut": f"2027-{mois:02d}-{rng.randint(1, 28):02d}",
            "date_fin": f"2027-{mois:02d}-{rng.randint(1, 28):02d}",
            "categorie": rng.choice(CATEGORIES),
        })
    with open(os.path.join(SOURCES, "programmation.json"), "w",
              encoding="utf-8") as f:
        json.dump(evenements, f, ensure_ascii=False, indent=1)

    # --- billetterie ----------------------------------------------------
    chemin = os.path.join(SOURCES, "billetterie.csv")
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id_billet", "evenement_ref", "lieu", "ville",
                    "date", "recette"])
        lignes = []
        for i in range(1, 2986):
            ev = rng.choice(evenements)
            lieu = rng.choice(partenaires)["nom"]
            recette = montant_melange(rng.randint(800, 45000))
            if rng.random() < 0.02:
                recette = ""  # champ vide volontaire
            lignes.append([
                f"BIL-{i:05d}", ev["ref"], variante(lieu),
                rng.choice(VILLES),
                date_melangee(f"2027-{rng.randint(1, 12):02d}-"
                              f"{rng.randint(1, 28):02d}"),
                recette,
            ])
        for k in range(15):  # références invalides volontaires
            lignes.append([
                f"BIL-{2986 + k:05d}", "EV-999",
                rng.choice(partenaires)["nom"], rng.choice(VILLES),
                "2027-06-15", "25,00 €",
            ])
        w.writerows(lignes)
        w.writerows(lignes[:40])  # 40 doublons exacts en fin de fichier

    # --- comptabilité ----------------------------------------------------
    chemin = os.path.join(SOURCES, "comptabilite.csv")
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ecriture_id", "code_org", "organisme", "date",
                    "montant", "sens"])
        for i in range(1, 601):
            partenaire = rng.choice(partenaires)
            avec_code = rng.random() < 0.7
            w.writerow([
                f"ECR-{i:04d}",
                partenaire["code"] if avec_code else "",
                variante(partenaire["nom"]),
                date_melangee(f"2027-{rng.randint(1, 12):02d}-"
                              f"{rng.randint(1, 28):02d}"),
                montant_melange(rng.randint(5000, 900000)),
                rng.choice(["recette", "dépense"]),
            ])

    # --- newsletter -------------------------------------------------------
    chemin = os.path.join(SOURCES, "newsletter.csv")
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["email", "nom", "organisation", "categorie"])
        prenoms = ["ana", "karim", "sofia", "tomas", "ines", "jonas",
                   "marta", "lea", "omar", "nina", "hugo", "awa"]
        for i in range(1, 1501):
            partenaire = rng.choice(partenaires)
            categorie = rng.choice(CATEGORIES)
            if rng.random() < 0.3:
                categorie = categorie.upper()
            organisation = variante(partenaire["nom"])
            if rng.random() < 0.02:
                organisation = ""  # champ vide volontaire
            w.writerow([
                f"{rng.choice(prenoms)}{i}@exemple.fr",
                f"Abonné {i}",
                organisation,
                categorie,
            ])
    print(f"Sources générées dans {SOURCES} : partenaires 250, "
          "programmation 120, billetterie 3040 lignes (dont 40 doublons "
          "et 15 références invalides), comptabilité 600, newsletter 1500.")


if __name__ == "__main__":
    main()
