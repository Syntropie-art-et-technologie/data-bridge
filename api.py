"""API HTTP optionnelle (FastAPI) de data-bridge.

    pip install -r requirements.txt
    uvicorn api:app --reload
"""
import os

try:
    from fastapi import FastAPI, HTTPException
except ImportError as e:  # pragma: no cover
    raise SystemExit(
        "FastAPI n'est pas installé : pip install -r requirements.txt") from e

from bridge import quality
from bridge.store import Store

DB = os.environ.get("DATA_BRIDGE_DB", "data-bridge.db")
app = FastAPI(title="Syntropie data-bridge")


@app.get("/records")
def records(source: str | None = None):
    store = Store(DB)
    try:
        return store.tous(source=source)
    finally:
        store.fermer()


@app.get("/records/{rid}/lineage")
def lineage(rid: int):
    store = Store(DB)
    try:
        resultat = quality.lignee(store, rid)
        if resultat is None:
            raise HTTPException(status_code=404,
                                detail="enregistrement introuvable")
        return resultat
    finally:
        store.fermer()


@app.get("/quality")
def rapport():
    store = Store(DB)
    try:
        return quality.rapport_qualite(store)
    finally:
        store.fermer()


@app.get("/runs")
def runs():
    store = Store(DB)
    try:
        return store.executions()
    finally:
        store.fermer()
