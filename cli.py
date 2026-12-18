#!/usr/bin/env python3
"""Interface en ligne de commande de data-bridge.

    python data/generate_sources.py
    python cli.py --db bridge.db sync
    python cli.py --db bridge.db quality
    python cli.py --db bridge.db lineage 42
    python cli.py --db bridge.db dashboard
    python cli.py --db bridge.db sync        # seconde passe : incrémental

La source « programmation » est lue par le connecteur API : la CLI
démarre un mini-serveur HTTP local qui sert data/sources/.
"""
import argparse
import functools
import http.server
import json
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bridge import quality, sync
from bridge.store import Store

ICI = os.path.dirname(os.path.abspath(__file__))
SOURCES_DIR = os.path.join(ICI, "data", "sources")
PORT_API = 8765


def sources_config():
    return [
        {"nom": "partenaires", "role": "partenaires", "type": "json",
         "chemin": os.path.join(SOURCES_DIR, "partenaires.json")},
        {"nom": "programmation", "role": "programmation", "type": "api",
         "url": f"http://127.0.0.1:{PORT_API}/programmation.json"},
        {"nom": "billetterie", "role": "billetterie", "type": "csv",
         "chemin": os.path.join(SOURCES_DIR, "billetterie.csv")},
        {"nom": "comptabilite", "role": "comptabilite", "type": "csv",
         "chemin": os.path.join(SOURCES_DIR, "comptabilite.csv")},
        {"nom": "newsletter", "role": "newsletter", "type": "csv",
         "chemin": os.path.join(SOURCES_DIR, "newsletter.csv")},
    ]


def _demarrer_serveur():
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=SOURCES_DIR)
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", PORT_API), handler)
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    return serveur


def main(argv=None):
    p = argparse.ArgumentParser(prog="data-bridge")
    p.add_argument("--db", default="data-bridge.db")
    sous = p.add_subparsers(dest="cmd", required=True)
    sous.add_parser("sync")
    sous.add_parser("quality")
    s = sous.add_parser("lineage")
    s.add_argument("id", type=int)
    sous.add_parser("dashboard")

    args = p.parse_args(argv)
    store = Store(args.db)
    try:
        if args.cmd == "sync":
            serveur = _demarrer_serveur()
            try:
                for cfg in sources_config():
                    compteurs = sync.synchroniser(store, cfg)
                    print(f"{cfg['nom']:<14} {compteurs}")
            finally:
                serveur.shutdown()
        elif args.cmd == "quality":
            print(json.dumps(quality.rapport_qualite(store),
                             ensure_ascii=False, indent=2))
        elif args.cmd == "lineage":
            resultat = quality.lignee(store, args.id)
            if resultat is None:
                print(f"enregistrement {args.id} introuvable")
                return 1
            print(json.dumps(resultat, ensure_ascii=False, indent=2))
        elif args.cmd == "dashboard":
            rapport = quality.rapport_qualite(store)
            chemin = os.path.join(ICI, "web", "dashboard.html")
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(_html_dashboard(rapport))
            print(f"Tableau de bord écrit : {chemin}")
    finally:
        store.fermer()
    return 0


def _html_dashboard(rapport):
    lignes = ""
    max_total = max((b["total"] for b in rapport["par_source"].values()),
                    default=1)
    for source, bloc in rapport["par_source"].items():
        largeur = round(100 * bloc["total"] / max_total)
        lignes += (
            f"<tr><td>{source}</td><td>{bloc['total']}</td>"
            f"<td><div style='background:#2b6cb0;height:14px;"
            f"width:{largeur}%'></div></td>"
            f"<td>{bloc.get('taux_manquants_pct', 0)} %</td></tr>\n")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head><meta charset="utf-8">
<title>data-bridge — Syntropie</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;background:#0b0e13;
color:#e8ecf1}}table{{border-collapse:collapse}}td,th{{padding:.4rem .8rem;
border-bottom:1px solid #333}}</style></head>
<body>
<h1>data-bridge — état des synchronisations</h1>
<p>{rapport['total_enregistrements']} enregistrements consolidés,
{rapport['total_entites']} entités,
{len(rapport['references_invalides'])} références invalides,
{rapport['propositions_en_attente']} propositions de rapprochement
en attente de validation humaine.</p>
<table>
<tr><th>Source</th><th>Enregistrements</th><th></th>
<th>Champs manquants</th></tr>
{lignes}</table>
<p>Un démonstrateur de <a style="color:#7ab3ff"
href="https://syntropie.netlify.app">Syntropie</a> —
syntropie.art@gmail.com</p>
</body></html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
