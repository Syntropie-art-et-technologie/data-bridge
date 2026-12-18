"""Stockage consolidé SQLite : entités, enregistrements, exécutions.

Chaque enregistrement garde sa source, son identifiant d'origine,
l'empreinte de son contenu normalisé et la liste des transformations
appliquées : la provenance de chaque donnée consolidée est retrouvable.
"""
import json
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS entites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,
    nom_affiche TEXT NOT NULL,
    cle_nom TEXT NOT NULL,
    code TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_entites_code
    ON entites(code) WHERE code IS NOT NULL;
CREATE TABLE IF NOT EXISTS enregistrements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    type TEXT NOT NULL,
    empreinte TEXT NOT NULL,
    donnees TEXT NOT NULL,
    transformations TEXT NOT NULL,
    entite_id INTEGER REFERENCES entites(id),
    run_id INTEGER,
    cree_le TEXT NOT NULL,
    maj_le TEXT NOT NULL,
    UNIQUE(source, source_id)
);
CREATE TABLE IF NOT EXISTS propositions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    enregistrement_id INTEGER NOT NULL,
    entite_id INTEGER NOT NULL,
    score REAL NOT NULL,
    statut TEXT NOT NULL DEFAULT 'en_attente'
);
CREATE TABLE IF NOT EXISTS executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demarre_le TEXT NOT NULL,
    source TEXT NOT NULL,
    lus INTEGER DEFAULT 0,
    inseres INTEGER DEFAULT 0,
    modifies INTEGER DEFAULT 0,
    ignores INTEGER DEFAULT 0,
    erreurs INTEGER DEFAULT 0,
    message TEXT
);
"""


def _maintenant():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, chemin):
        self.db = sqlite3.connect(chemin)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def fermer(self):
        self.db.close()

    # --- entités -----------------------------------------------------
    def entite_par_code(self, code):
        row = self.db.execute(
            "SELECT * FROM entites WHERE code = ?", (code,)).fetchone()
        return dict(row) if row else None

    def entite_par_cle(self, cle_nom):
        row = self.db.execute(
            "SELECT * FROM entites WHERE cle_nom = ?", (cle_nom,)).fetchone()
        return dict(row) if row else None

    def entites(self):
        return [dict(r) for r in
                self.db.execute("SELECT * FROM entites ORDER BY id")]

    def creer_entite(self, type_, nom_affiche, cle_nom, code=None):
        cur = self.db.execute(
            "INSERT INTO entites (type, nom_affiche, cle_nom, code)"
            " VALUES (?,?,?,?)", (type_, nom_affiche, cle_nom, code))
        self.db.commit()
        return cur.lastrowid

    # --- enregistrements ---------------------------------------------
    def enregistrement(self, source, source_id):
        row = self.db.execute(
            "SELECT * FROM enregistrements WHERE source = ? AND source_id = ?",
            (source, source_id)).fetchone()
        return self._dict(row) if row else None

    def par_id(self, rid):
        row = self.db.execute(
            "SELECT * FROM enregistrements WHERE id = ?", (rid,)).fetchone()
        return self._dict(row) if row else None

    def tous(self, source=None):
        if source:
            rows = self.db.execute(
                "SELECT * FROM enregistrements WHERE source = ? ORDER BY id",
                (source,)).fetchall()
        else:
            rows = self.db.execute(
                "SELECT * FROM enregistrements ORDER BY id").fetchall()
        return [self._dict(r) for r in rows]

    def inserer(self, source, source_id, type_, empreinte, donnees,
                transformations, entite_id, run_id):
        cur = self.db.execute(
            "INSERT INTO enregistrements (source, source_id, type,"
            " empreinte, donnees, transformations, entite_id, run_id,"
            " cree_le, maj_le) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (source, source_id, type_, empreinte,
             json.dumps(donnees, ensure_ascii=False),
             json.dumps(transformations, ensure_ascii=False),
             entite_id, run_id, _maintenant(), _maintenant()))
        self.db.commit()
        return cur.lastrowid

    def mettre_a_jour(self, rid, empreinte, donnees, transformations,
                      entite_id, run_id):
        self.db.execute(
            "UPDATE enregistrements SET empreinte = ?, donnees = ?,"
            " transformations = ?, entite_id = ?, run_id = ?, maj_le = ?"
            " WHERE id = ?",
            (empreinte, json.dumps(donnees, ensure_ascii=False),
             json.dumps(transformations, ensure_ascii=False),
             entite_id, run_id, _maintenant(), rid))
        self.db.commit()

    def ajouter_proposition(self, enregistrement_id, entite_id, score):
        self.db.execute(
            "INSERT INTO propositions (enregistrement_id, entite_id, score)"
            " VALUES (?,?,?)", (enregistrement_id, entite_id, score))
        self.db.commit()

    def propositions(self):
        rows = self.db.execute(
            "SELECT * FROM propositions ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    # --- exécutions ----------------------------------------------------
    def demarrer_execution(self, source):
        cur = self.db.execute(
            "INSERT INTO executions (demarre_le, source) VALUES (?,?)",
            (_maintenant(), source))
        self.db.commit()
        return cur.lastrowid

    def terminer_execution(self, run_id, compteurs, message=None):
        self.db.execute(
            "UPDATE executions SET lus = ?, inseres = ?, modifies = ?,"
            " ignores = ?, erreurs = ?, message = ? WHERE id = ?",
            (compteurs.get("lus", 0), compteurs.get("inseres", 0),
             compteurs.get("modifies", 0), compteurs.get("ignores", 0),
             compteurs.get("erreurs", 0), message, run_id))
        self.db.commit()

    def executions(self):
        return [dict(r) for r in
                self.db.execute("SELECT * FROM executions ORDER BY id")]

    @staticmethod
    def _dict(row):
        d = dict(row)
        d["donnees"] = json.loads(d["donnees"])
        d["transformations"] = json.loads(d["transformations"])
        return d
