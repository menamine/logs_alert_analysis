"""
main.py — Point d'entrée de l'API FastAPI.

Lance le serveur uvicorn sur http://localhost:8000.
La documentation interactive (Swagger UI) est disponible sur /docs.

Architecture :
  FastAPI app
    ├── POST /make_analysis    → api/routes/make_analysis.py
    ├── POST /analyse_incident → api/routes/analyse_incident.py
    └── POST /generate_report  → api/routes/generate_report.py

CORS activé avec allow_origins=["*"] pour faciliter le développement
de la future app web React qui consommera ces endpoints.
"""

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Charger les variables d'environnement (.env) avant tout import de nœuds
load_dotenv()

from api.routes.analyse_incident import router as incident_router
from api.routes.generate_report import router as report_router
from api.routes.make_analysis import router as analysis_router

# ── Application FastAPI ───────────────────────────────────────────────────────

app = FastAPI(
    title="Infrastructure Analysis API",
    description=(
        "API d'analyse de logs d'infrastructure pour Jean (CTO) — Devoteam.\n\n"
        "**Pipeline LangGraph multi-nœuds** :\n"
        "- **ingestion** : chargement pandas + statistiques globales\n"
        "- **anomaly_detection** : détection par seuils vectorisés\n"
        "- **context_generation** : regroupement en incidents + patterns temporels\n"
        "- **llm_recommendation** : recommandations générées par Claude\n\n"
        "Chaque endpoint active un sous-ensemble du pipeline selon le besoin."
    ),
    version="1.0.0",
    contact={"name": "Devoteam Test Technique"},
)

# ── CORS (pour un future intégration avec une app web React) ──────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],       # À restreindre en production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Inclusion des routers ─────────────────────────────────────────────────────
app.include_router(analysis_router, tags=["1 · Analyse globale"])
app.include_router(incident_router, tags=["2 · Incidents"])
app.include_router(report_router,   tags=["3 · Rapport complet"])


# ── Lancement ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
