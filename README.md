# data-bridge — infrastructures de données et interopérabilité

*Un projet du laboratoire public de [Syntropie](https://syntropie.netlify.app), agence de production et d'ingénierie culturelle — Paris.*
*Contact : syntropie.art@gmail.com · GitHub : [Syntropie-art-et-technologie](https://github.com/Syntropie-art-et-technologie)*

---

## Français

### Ce que démontre ce projet

La demande systémique n° 2 du classement Syntropie 2027 — **infrastructures de données et interopérabilité** (93/100) : réunir plusieurs systèmes d'information indépendants (billetterie, partenaires, comptabilité, programmation, newsletter) dans une infrastructure commune, contrôlée et actualisable.

Il prolonge le pipeline de données culturelles du laboratoire : le pipeline *collecte et transforme* ; data-bridge ajoute la **synchronisation incrémentale, la réconciliation d'identités, le contrôle qualité et la traçabilité** entre plusieurs systèmes.

### Fonctionnalités

1. **Connecteurs multisources** — CSV, JSON et API HTTP locale.
2. **Normalisation** — noms (pliage des accents et de la casse), dates vers ISO, montants en centimes entiers avec devise, catégories harmonisées.
3. **Réconciliation d'identités** — correspondance certaine par identifiant explicite ou nom normalisé égal ; les noms proches (similarité ≥ 0,85) deviennent des **propositions soumises à validation humaine, jamais des fusions automatiques**.
4. **Contrôle qualité** — taux de champs manquants par source, doublons, références invalides (une vente rattachée à un événement absent).
5. **Synchronisation incrémentale** — empreinte de contenu par enregistrement : une nouvelle passe ne modifie que ce qui a changé.
6. **Traçabilité** — chaque enregistrement consolidé garde sa source, son identifiant d'origine et la liste des transformations appliquées.
7. **API et tableau de bord** — consultation des données consolidées, du rapport qualité et de l'historique des synchronisations.

### Architecture

```
data-bridge/
├── bridge/
│   ├── connectors.py  # CSV, JSON, API HTTP (urllib)
│   ├── normalize.py   # noms, dates, montants, catégories
│   ├── sync.py        # moteur : transformation, réconciliation, incrémental
│   ├── store.py       # SQLite : entités, enregistrements, exécutions
│   └── quality.py     # rapport qualité et lignée (provenance)
├── cli.py             # sync / quality / lineage / dashboard
├── api.py             # API HTTP optionnelle (FastAPI)
├── data/
│   ├── generate_sources.py
│   └── sources/       # 5 sources fictives de La Traverse des Brumes
├── web/dashboard.html # tableau de bord généré par la CLI
├── tests/             # 8 tests unitaires (unittest)
└── RESULTATS.md
```

### Utilisation

Aucune dépendance pour le cœur (Python 3.10+, bibliothèque standard) :

```bash
python data/generate_sources.py
python cli.py --db demo.db sync       # 5 470 enregistrements consolidés
python cli.py --db demo.db sync       # seconde passe : 0 modification
python cli.py --db demo.db quality
python cli.py --db demo.db lineage 300
python cli.py --db demo.db dashboard  # web/dashboard.html
python -m unittest discover -s tests
```

La source « programmation » est lue par le **connecteur API** : la CLI démarre un mini-serveur HTTP local qui sert `data/sources/`. Les volumes suivent la spécification : billetterie 3 000 réservations (+ 40 doublons volontaires et 15 références à un événement absent), partenaires 250, comptabilité 600, programmation 120, newsletter 1 500. Résultats réels dans `RESULTATS.md` : 5 470 enregistrements, 250 organisations réconciliées, 15 références invalides détectées, champs manquants mesurés par source (0,51 % billetterie, 0,8 % newsletter).

### Écarts par rapport à la spécification initiale

- La billetterie générée compte 3 040 lignes lues (3 000 uniques + les 40 doublons volontaires), pour 5 470 enregistrements consolidés au total.
- Le tableau de bord est une **page HTML statique générée** par la CLI (barres en CSS), et non une application JavaScript servie.
- L'arborescence du dépôt a été construite localement : la spécification d'origine ne la fournissait pas.

### Limites

Le démonstrateur synchronise cinq sources contrôlées ; les connecteurs propriétaires demandent l'étude des API et des autorisations de chaque client. SQLite convient au démonstrateur et aux petits déploiements ; une infrastructure fortement concurrente appellerait une autre architecture. La synchronisation universelle en temps réel n'est pas l'objet de ce projet.

### Applications commerciales

C'est le socle de l'offre **Syntropie Data** : billetterie → fréquentation consolidée, CRM → registre relationnel, formulaires → tableau de bord, archives → moteur de recherche. L'indicateur suivi est le temps consacré aux rapprochements manuels. Les budgets de la spécification d'origine sont des estimations à vérifier : syntropie.art@gmail.com.

---

## English

### What this project demonstrates

Systemic demand #2 in Syntropie's 2027 ranking — **data infrastructures and interoperability** (93/100): bringing independent information systems (ticketing, partners, accounting, programming, newsletter) into one shared, quality-controlled, incrementally updated infrastructure.

### Features

Multi-source connectors (CSV, JSON, local HTTP API); normalization (accent/case-folded names, ISO dates, integer-cent amounts, harmonized categories); identity reconciliation — certain matches by explicit identifier or exact normalized name, near matches (similarity ≥ 0.85) stored as **proposals for human validation, never auto-merged**; quality reporting (missing-field rates, duplicates, invalid references); incremental synchronization by content fingerprint; full lineage for every consolidated record; optional FastAPI layer and a generated HTML dashboard.

### Usage

Standard library only (Python 3.10+):

```bash
python data/generate_sources.py
python cli.py --db demo.db sync       # 5,470 consolidated records
python cli.py --db demo.db sync       # second pass: 0 changes
python cli.py --db demo.db quality
python -m unittest discover -s tests  # 8 tests, all passing
```

The sample data belongs to **La Traverse des Brumes**, a fictional cultural institution: 3,000 ticketing rows (plus 40 deliberate duplicates and 15 references to a missing event), 250 partners, 600 accounting entries, 120 events read through the API connector, 1,500 newsletter rows. Real outputs in `RESULTATS.md`: 250 reconciled organizations, 15 invalid references detected, per-source missing-field rates measured.

### Limitations and deviations

The generated ticketing file holds 3,040 read lines (3,000 unique + 40 deliberate duplicates). The dashboard is a generated static HTML page rather than a served JavaScript application. SQLite fits the demonstrator and small deployments; high-concurrency infrastructures need a different architecture.

### Commercial applications

The foundation of the **Syntropie Data** offer: ticketing → consolidated attendance, CRM → relational register, forms → dashboards, archives → search. Contact: syntropie.art@gmail.com · https://syntropie.netlify.app
