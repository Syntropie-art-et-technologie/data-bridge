"""Rapport qualité et traçabilité des données consolidées."""

CHAMPS_CONTROLES = {
    "transaction": ["evenement_ref", "lieu", "date", "montant_centimes"],
    "ecriture": ["organisme", "date", "montant_centimes"],
    "evenement": ["titre", "lieu", "date_debut"],
    "abonnement": ["nom", "organisation", "categorie"],
    "organisation": ["nom", "ville", "type_org"],
}


def rapport_qualite(store):
    enregistrements = store.tous()
    refs_evenements = {
        r["source_id"] for r in enregistrements if r["type"] == "evenement"
    }
    par_source = {}
    references_invalides = []
    sans_entite = 0
    for r in enregistrements:
        bloc = par_source.setdefault(
            r["source"], {"total": 0, "champs_manquants": 0,
                          "champs_controles": 0})
        bloc["total"] += 1
        for champ in CHAMPS_CONTROLES.get(r["type"], []):
            bloc["champs_controles"] += 1
            if r["donnees"].get(champ) in (None, ""):
                bloc["champs_manquants"] += 1
        if r["type"] == "transaction":
            ref = r["donnees"].get("evenement_ref")
            if ref and ref not in refs_evenements:
                references_invalides.append(
                    {"source": r["source"], "source_id": r["source_id"],
                     "evenement_ref": ref})
        if r["entite_id"] is None and r["type"] != "organisation":
            sans_entite += 1
    for bloc in par_source.values():
        if bloc["champs_controles"]:
            bloc["taux_manquants_pct"] = round(
                100.0 * bloc["champs_manquants"] / bloc["champs_controles"], 2)
    return {
        "total_enregistrements": len(enregistrements),
        "total_entites": len(store.entites()),
        "par_source": par_source,
        "references_invalides": references_invalides,
        "propositions_en_attente": len(
            [p for p in store.propositions() if p["statut"] == "en_attente"]),
        "enregistrements_sans_entite": sans_entite,
        "executions": store.executions(),
    }


def lignee(store, enregistrement_id):
    """Provenance complète d'un enregistrement consolidé."""
    r = store.par_id(enregistrement_id)
    if r is None:
        return None
    entite = None
    if r["entite_id"] is not None:
        for e in store.entites():
            if e["id"] == r["entite_id"]:
                entite = e
                break
    return {
        "id": r["id"],
        "source": r["source"],
        "source_id": r["source_id"],
        "type": r["type"],
        "donnees": r["donnees"],
        "transformations": r["transformations"],
        "entite": entite,
        "cree_le": r["cree_le"],
        "maj_le": r["maj_le"],
        "run_id": r["run_id"],
    }
