"""Moteur de synchronisation : connecteurs, normalisation,
réconciliation d'identités, synchronisation incrémentale.

Règles de réconciliation des organisations :
- identifiant explicite (code) concordant -> correspondance certaine ;
- nom normalisé strictement égal -> correspondance certaine ;
- nom proche (similarité >= 0,85) -> proposition soumise à validation
  humaine, jamais de fusion automatique ;
- sinon -> enregistrement sans rattachement, signalé au rapport qualité.
"""
import difflib
import hashlib
import json

from . import connectors, normalize

SEUIL_AMBIGU = 0.85


def _empreinte(donnees):
    brut = json.dumps(donnees, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()


def _note(transformations, champ, avant, apres):
    if avant is not None and str(avant) != str(apres):
        transformations.append(f"{champ}: {avant} -> {apres}")


def resoudre_organisation(store, nom, code=None):
    """Retourne (entite_id, statut, proposition).

    statut : 'certain', 'ambigu' ou 'inconnu'. En cas d'ambiguïté,
    proposition vaut (entite_id_candidate, score) et entite_id est None.
    """
    if code:
        entite = store.entite_par_code(code)
        if entite:
            return entite["id"], "certain", None
    cle = normalize.plier(nom)
    if cle:
        entite = store.entite_par_cle(cle)
        if entite:
            return entite["id"], "certain", None
        meilleur, meilleur_score = None, 0.0
        for entite in store.entites():
            score = difflib.SequenceMatcher(
                None, cle, entite["cle_nom"]).ratio()
            if score > meilleur_score:
                meilleur, meilleur_score = entite, score
        if meilleur is not None and meilleur_score >= SEUIL_AMBIGU:
            return None, "ambigu", (meilleur["id"], round(meilleur_score, 3))
    return None, "inconnu", None


def _transformer(role, brut):
    """Transforme une ligne brute en (source_id, type, donnees, transfos)."""
    t = []
    if role == "partenaires":
        donnees = {
            "nom": brut.get("nom"),
            "ville": brut.get("ville"),
            "type_org": brut.get("type"),
        }
        return brut.get("code"), "organisation", donnees, t
    if role == "billetterie":
        date_iso = normalize.parse_date(brut.get("date"))
        _note(t, "date", brut.get("date"), date_iso)
        centimes, devise = normalize.parse_montant(brut.get("recette"))
        _note(t, "recette", brut.get("recette"),
              f"{centimes} centimes {devise}" if centimes is not None else None)
        donnees = {
            "evenement_ref": brut.get("evenement_ref"),
            "lieu": brut.get("lieu"),
            "ville": brut.get("ville"),
            "date": date_iso,
            "montant_centimes": centimes,
            "devise": devise,
        }
        return brut.get("id_billet"), "transaction", donnees, t
    if role == "comptabilite":
        date_iso = normalize.parse_date(brut.get("date"))
        _note(t, "date", brut.get("date"), date_iso)
        centimes, devise = normalize.parse_montant(brut.get("montant"))
        _note(t, "montant", brut.get("montant"),
              f"{centimes} centimes {devise}" if centimes is not None else None)
        donnees = {
            "organisme": brut.get("organisme"),
            "code_org": brut.get("code_org") or None,
            "date": date_iso,
            "montant_centimes": centimes,
            "devise": devise,
            "sens": brut.get("sens"),
        }
        return brut.get("ecriture_id"), "ecriture", donnees, t
    if role == "programmation":
        donnees = {
            "titre": brut.get("titre"),
            "lieu": brut.get("lieu"),
            "date_debut": normalize.parse_date(brut.get("date_debut")),
            "date_fin": normalize.parse_date(brut.get("date_fin")),
            "categorie": normalize.normaliser_categorie(brut.get("categorie")),
        }
        return brut.get("ref"), "evenement", donnees, t
    if role == "newsletter":
        donnees = {
            "nom": brut.get("nom"),
            "organisation": brut.get("organisation"),
            "categorie": normalize.normaliser_categorie(brut.get("categorie")),
        }
        return brut.get("email"), "abonnement", donnees, t
    raise ValueError(f"rôle inconnu : {role}")


def _organisation_de(role, brut):
    """(nom, code) de l'organisation associée à une ligne brute."""
    if role == "partenaires":
        return brut.get("nom"), brut.get("code")
    if role == "billetterie":
        return brut.get("lieu"), None
    if role == "comptabilite":
        return brut.get("organisme"), brut.get("code_org") or None
    if role == "programmation":
        return brut.get("lieu"), None
    if role == "newsletter":
        return brut.get("organisation"), None
    return None, None


def _lire(source_cfg):
    type_ = source_cfg["type"]
    if type_ == "csv":
        return connectors.lire_csv(source_cfg["chemin"])
    if type_ == "json":
        return connectors.lire_json(source_cfg["chemin"])
    if type_ == "api":
        return connectors.lire_api(source_cfg["url"])
    raise ValueError(f"type de source inconnu : {type_}")


def synchroniser(store, source_cfg):
    """Synchronise une source. Retourne le compteur de l'exécution.

    Une source illisible produit une exécution en erreur et laisse
    les données consolidées intactes.
    """
    nom = source_cfg["nom"]
    role = source_cfg["role"]
    run_id = store.demarrer_execution(nom)
    compteurs = {"lus": 0, "inseres": 0, "modifies": 0,
                 "ignores": 0, "erreurs": 0}
    try:
        lignes = _lire(source_cfg)
    except connectors.ErreurSource as e:
        compteurs["erreurs"] = 1
        store.terminer_execution(run_id, compteurs, message=str(e))
        return compteurs
    for brut in lignes:
        compteurs["lus"] += 1
        try:
            source_id, type_, donnees, transformations = \
                _transformer(role, brut)
            if not source_id:
                compteurs["erreurs"] += 1
                continue
            nom_org, code_org = _organisation_de(role, brut)
            if role == "partenaires":
                # Le référentiel fait autorité : chaque partenaire devient
                # une entité, identifiée par son code, sans rapprochement.
                existante = (store.entite_par_code(code_org)
                             if code_org else None)
                if existante is not None:
                    entite_id = existante["id"]
                else:
                    entite_id = store.creer_entite(
                        "organisation", nom_org,
                        normalize.plier(nom_org), code_org)
            else:
                entite_id, statut, proposition = resoudre_organisation(
                    store, nom_org, code_org)
            empreinte = _empreinte(donnees)
            existant = store.enregistrement(nom, source_id)
            if existant is None:
                rid = store.inserer(nom, source_id, type_, empreinte,
                                    donnees, transformations, entite_id,
                                    run_id)
                compteurs["inseres"] += 1
                if role != "partenaires" and statut == "ambigu":
                    store.ajouter_proposition(rid, proposition[0],
                                              proposition[1])
            elif existant["empreinte"] == empreinte:
                compteurs["ignores"] += 1
            else:
                store.mettre_a_jour(existant["id"], empreinte, donnees,
                                    transformations, entite_id, run_id)
                compteurs["modifies"] += 1
        except Exception:
            compteurs["erreurs"] += 1
    store.terminer_execution(run_id, compteurs)
    return compteurs
