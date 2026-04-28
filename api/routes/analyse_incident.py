"""
api/routes/analyse_incident.py — POST /analyse_incident

Endpoint d'analyse des incidents :
  - Reçoit le fichier JSON via multipart/form-data avec un champ : "file"
  - Exécute le pipeline : ingestion → anomaly_detection → context_generation
  - Retourne la liste des incidents regroupés, les métriques les plus touchées
    et les patterns temporels
"""

import json

from fastapi import APIRouter, File, HTTPException, UploadFile

from api.schemas import IncidentResponse
from graph import build_incident_graph


router = APIRouter()

# Graphe compilé une seule fois à l'import avec les étape : 
# ingestion -> anomaly_detection -> context_generation
_graph = build_incident_graph()

@router.post(
    "/analyse_incident",
    response_model=IncidentResponse,
    summary="Détection et analyse des incidents",
    description=(
        "Uploade un fichier JSON de métriques d'infrastructure et retourne "
        "la liste des incidents détectés (anomalies groupées), leur sévérité, "
        "durée et métriques affectées, ainsi que les patterns temporels récurrents."
    ),
)
async def analyse_incident(file: UploadFile = File(..., description="Fichier JSON de métriques")):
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

    # 2. Exécution du pipeline LangGraph
    #    Nœuds : ingestion → anomaly_detection → context_generation
    try:
        result = _graph.invoke({"raw_records": records})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de l'analyse : {e}")

    # 3. Construction de la réponse
    return IncidentResponse(
        total_anomalies=result["anomaly_count"],
        critical_count=result["critical_count"],
        warning_count=result["warning_count"],
        incidents=result["incidents"],
        patterns=result["patterns"],
    )
