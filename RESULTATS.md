# Résultats d'exécution — data-bridge

Exécutions réelles du 18 décembre 2026 (Python 3.12.3).

## Tests unitaires

```
$ python3 -m unittest discover -s tests
Ran 8 tests in 0.025s
OK
```

8 tests : normalisation des dates vers ISO, montants en centimes
exacts, import CSV et JSON avec comptage exact, double
synchronisation sans doublon, mise à jour incrémentale d'un seul
enregistrement, identité ambiguë sans fusion automatique (proposition
à 0,85+), provenance complète d'un enregistrement, source API
indisponible sans perte des données consolidées.

## Démonstration sur les cinq sources fictives

```
$ python3 data/generate_sources.py
partenaires 250, programmation 120, billetterie 3040 lignes
(dont 40 doublons et 15 références invalides), comptabilité 600,
newsletter 1500

$ python3 cli.py --db demo.db sync        # première passe
partenaires    lus 250,  inseres 250
programmation  lus 120,  inseres 120     (lue par le connecteur API HTTP local)
billetterie    lus 3040, inseres 3000, ignores 40   (les doublons)
comptabilite   lus 600,  inseres 600
newsletter     lus 1500, inseres 1500

$ python3 cli.py --db demo.db sync        # seconde passe : incrémental pur
les cinq sources : inseres 0, modifies 0, tout est ignoré (inchangé)
```

## Rapport qualité après consolidation

```
enregistrements : 5470
entités (organisations) : 250
références invalides : 15 (billetterie -> EV-999, événement absent)
champs manquants : billetterie 0,51 %, newsletter 0,8 %, autres 0 %
enregistrements sans entité : 36 (organisations vides de la newsletter)
propositions de rapprochement en attente : 0 sur le corpus complet
  (toutes les variantes de noms se résolvent exactement après pliage ;
   le chemin ambigu est couvert par le test unitaire dédié)
```

## Traçabilité (exemple)

```
$ python3 cli.py --db demo.db lineage 300
id 300 — source programmation, source_id EV-050, entité résolue :
Collectif des Forges Grenoble (ORG-016), avec ses transformations.
```

## API FastAPI (test de fumée, environnement virtuel)

```
GET /quality              -> 200, 5470 enregistrements
GET /records/300/lineage  -> 200, programmation EV-050
GET /runs                 -> 200, 5 exécutions
```
