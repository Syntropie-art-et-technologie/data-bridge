"""Tests minimaux de data-bridge (spec §3.6)."""
import csv
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from bridge import connectors, normalize, quality, sync
from bridge.store import Store

PARTENAIRES = [
    {"code": "ORG-001", "nom": "Théâtre des Brumes Lyon",
     "ville": "Lyon", "type": "lieu"},
    {"code": "ORG-002", "nom": "Musée du Canal Rennes",
     "ville": "Rennes", "type": "lieu"},
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(os.path.join(self.tmp.name, "test.db"))
        self.chemin_partenaires = self._ecrire_json(
            "partenaires.json", PARTENAIRES)
        sync.synchroniser(self.store, {
            "nom": "partenaires", "role": "partenaires", "type": "json",
            "chemin": self.chemin_partenaires})

    def tearDown(self):
        self.store.fermer()
        self.tmp.cleanup()

    def _ecrire_json(self, nom, donnees):
        chemin = os.path.join(self.tmp.name, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False)
        return chemin

    def _ecrire_csv(self, nom, entetes, lignes):
        chemin = os.path.join(self.tmp.name, nom)
        with open(chemin, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(entetes)
            w.writerows(lignes)
        return chemin


class TestNormalisation(unittest.TestCase):
    def test_dates_vers_iso(self):
        self.assertEqual(normalize.parse_date("15/04/2027"), "2027-04-15")
        self.assertEqual(normalize.parse_date("2027-04-15"), "2027-04-15")
        self.assertEqual(normalize.parse_date("15.04.2027"), "2027-04-15")
        self.assertEqual(normalize.parse_date("15 avril 2027"), "2027-04-15")
        self.assertIsNone(normalize.parse_date("n'importe quoi"))

    def test_montants_centimes_exacts(self):
        self.assertEqual(normalize.parse_montant("1 250,00 €"),
                         (125000, "EUR"))
        self.assertEqual(normalize.parse_montant("1250.00"), (125000, "EUR"))
        self.assertEqual(normalize.parse_montant(12.5), (1250, "EUR"))
        self.assertEqual(normalize.parse_montant(""), (None, None))


class TestSynchronisation(Base):
    def _billetterie(self, lignes):
        chemin = self._ecrire_csv(
            "billetterie.csv",
            ["id_billet", "evenement_ref", "lieu", "ville", "date",
             "recette"], lignes)
        return {"nom": "billetterie", "role": "billetterie",
                "type": "csv", "chemin": chemin}

    def test_import_csv_et_json_comptage_exact(self):
        self.assertEqual(len(self.store.tous("partenaires")), 2)
        cfg = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "25,00 €"],
            ["BIL-2", "EV-002", "Musée du Canal Rennes", "Rennes",
             "2027-05-01", "30.00"],
        ])
        compteurs = sync.synchroniser(self.store, cfg)
        self.assertEqual(compteurs["lus"], 2)
        self.assertEqual(compteurs["inseres"], 2)
        self.assertEqual(len(self.store.tous("billetterie")), 2)

    def test_double_synchronisation_sans_doublon(self):
        cfg = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "25,00 €"],
        ])
        sync.synchroniser(self.store, cfg)
        compteurs = sync.synchroniser(self.store, cfg)
        self.assertEqual(compteurs["inseres"], 0)
        self.assertEqual(compteurs["ignores"], 1)
        self.assertEqual(len(self.store.tous("billetterie")), 1)

    def test_mise_a_jour_incrementale(self):
        cfg = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "25,00 €"],
            ["BIL-2", "EV-002", "Musée du Canal Rennes", "Rennes",
             "2027-05-01", "30.00"],
        ])
        sync.synchroniser(self.store, cfg)
        cfg2 = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "27,50 €"],  # seul enregistrement modifié
            ["BIL-2", "EV-002", "Musée du Canal Rennes", "Rennes",
             "2027-05-01", "30.00"],
        ])
        compteurs = sync.synchroniser(self.store, cfg2)
        self.assertEqual(compteurs["modifies"], 1)
        self.assertEqual(compteurs["ignores"], 1)
        rec = self.store.enregistrement("billetterie", "BIL-1")
        self.assertEqual(rec["donnees"]["montant_centimes"], 2750)

    def test_identite_ambigue_sans_fusion(self):
        # « Théâtre des Brumes » (sans la ville) est proche mais pas égal
        cfg = self._billetterie([
            ["BIL-9", "EV-001", "Théâtre des Brumes", "Lyon",
             "15/04/2027", "25,00 €"],
        ])
        sync.synchroniser(self.store, cfg)
        rec = self.store.enregistrement("billetterie", "BIL-9")
        self.assertIsNone(rec["entite_id"])
        propositions = self.store.propositions()
        self.assertEqual(len(propositions), 1)
        self.assertGreaterEqual(propositions[0]["score"], 0.85)

    def test_provenance_complete(self):
        cfg = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "25,00 €"],
        ])
        sync.synchroniser(self.store, cfg)
        rec = self.store.enregistrement("billetterie", "BIL-1")
        lignee = quality.lignee(self.store, rec["id"])
        self.assertEqual(lignee["source"], "billetterie")
        self.assertEqual(lignee["source_id"], "BIL-1")
        self.assertTrue(any("date" in t
                            for t in lignee["transformations"]))
        self.assertIsNotNone(lignee["entite"])

    def test_api_indisponible_sans_perte(self):
        cfg = self._billetterie([
            ["BIL-1", "EV-001", "Théâtre des Brumes Lyon", "Lyon",
             "15/04/2027", "25,00 €"],
        ])
        sync.synchroniser(self.store, cfg)
        avant = len(self.store.tous())
        with mock.patch("bridge.connectors.urllib.request.urlopen",
                        side_effect=urllib.error.URLError("hors ligne")):
            compteurs = sync.synchroniser(self.store, {
                "nom": "programmation", "role": "programmation",
                "type": "api", "url": "http://127.0.0.1:1/indisponible"})
        self.assertEqual(compteurs["erreurs"], 1)
        self.assertEqual(len(self.store.tous()), avant)


if __name__ == "__main__":
    unittest.main()
