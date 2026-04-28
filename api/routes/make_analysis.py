"""
api/routes/make_analysis.py — POST /make_analysis

Endpoint de statistiques globales :
  - Reçoit le fichier JSON via multipart/form-data (champ : "file")
  - Exécute uniquement le nœud ingestion du pipeline LangGraph
  - Retourne les statistiques (min / max / avg / p95) par métrique
    et la distribution des statuts de services
"""

import json

from fastapi import APIRouter, File, HTTPException, UploadFile

from api.schemas import AnalysisResponse
from graph import build_analysis_graph

router = APIRouter()

# Graphe compilé une seule fois à l'import → réutilisé à chaque requête
_graph = build_analysis_graph()


@router.post(
    "/make_analysis",
    response_model=AnalysisResponse,
    summary="Statistiques globales de l'infrastructure",
    description=(
        "Uploade un fichier JSON de métriques d'infrastructure et retourne "
        "les statistiques descriptives (min, max, moyenne, p95) pour chaque "
        "métrique ainsi que la distribution des statuts de services."
    ),
)
async def make_analysis(file: UploadFile = File(..., description="Fichier JSON de métriques")):
    # 1. Lecture et parsing du fichier uploadé
    try:
        content = await file.read()
        records = json.loads(content)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Fichier JSON invalide : {e}")
    # fichier mal formaté
    if not isinstance(records, list):
        raise HTTPException(
            status_code=400,
            detail="Le fichier JSON doit contenir une liste d'enregistrements.",
        )
    # fichier vide
    if len(records) == 0:
        raise HTTPException(status_code=400, detail="Le fichier JSON est vide.")

    # 2. Exécution du pipeline LangGraph (nœud : ingestion)
    try:
        result = _graph.invoke({"raw_records": records})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'analyse : {e}")

    # 3. Construction de la réponse
    return AnalysisResponse(
        analysis_period=result["analysis_period"],
        total_records=result["total_records"],
        stats=result["stats"],
        service_status_distribution=result["service_status_distribution"],
    )
