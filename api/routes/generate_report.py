"""
api/routes/generate_report.py — POST /generate_report

Endpoint de rapport complet :
  - Reçoit le fichier JSON via multipart/form-data (champ : "file")
  - Exécute le pipeline complet :
      ingestion → anomaly_detection → context_generation → llm_recommendation
  - Retourne un rapport structuré contenant :
      · Un résumé exécutif (KPIs globaux)
      · La liste des incidents détectés
      · Les recommandations priorisées générées par OpenAI GPT4 LLM

Note : cet endpoint effectue un appel à gpt-4o via LangChain — le temps de réponse
est donc plus long que les deux autres endpoints (~5–15 s selon le volume de données).
"""

import json

from fastapi import APIRouter, File, HTTPException, UploadFile

from api.schemas import ReportResponse, ReportSummary
from graph import build_report_graph

router = APIRouter()

# Graphe compilé une seule fois à l'import avec les étape : 
# ingestion -> anomaly_detection -> context_generation → llm_recommendation
_graph = build_report_graph()


@router.post(
    "/generate_report",
    response_model=ReportResponse,
    summary="Rapport complet avec recommandations LLM",
    description=(
        "Uploade un fichier JSON de métriques d'infrastructure et retourne "
        "un rapport complet : statistiques, incidents, patterns et recommandations "
        "concrètes générées par gpt-4o pour optimiser l'infrastructure."
    ),
)
async def generate_report(file: UploadFile = File(..., description="Fichier JSON de métriques")):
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

    # 2. Exécution du pipeline LangGraph complet
    #    Nœuds : ingestion → anomaly_detection → context_generation → llm_recommendation
    try:
        result = _graph.invoke({"raw_records": records})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération du rapport : {e}")

    # 3. Construction du résumé exécutif
    summary = ReportSummary(
        analysis_period=result["analysis_period"],
        total_records=result["total_records"],
        anomaly_count=result["anomaly_count"],
        critical_count=result["critical_count"],
        warning_count=result["warning_count"],
        most_affected_metrics=result["patterns"].get("most_affected_metrics", []),
    )

    # 4. Construction de la réponse complète
    response_data = ReportResponse(
        generated_at=result["generated_at"],
        summary=summary,
        incidents=result["incidents"],
        recommendations=result["recommendations"],
    )
    # save res data for sharing (optionnel)
    # with open('data.json', 'w') as f:
    #     json.dump(response_data.model_dump(), f)
    return response_data
