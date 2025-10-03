import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

app = FastAPI()

NOTION_TOKEN = os.getenv("NOTION_API_TOKEN", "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")
NOTION_DB_ID = os.getenv("NOTION_DATABASE_ID", "280c319c92db802db900c3b0b8913790")
TIME_ZONE = os.getenv("TIME_ZONE", "America/Mexico_City")

NOTION_HEADERS = {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json"
}

def get_tareas_hoy():
    url = f"https://api.notion.com/v1/databases/{NOTION_DB_ID}/query"
    payload = {
        "filter": {
            "property": "Hoy",
            "checkbox": {"equals": True}
        },
        "sorts": [{
            "timestamp": "last_edited_time",
            "direction": "ascending"
        }]
    }
    res = requests.post(url, headers=NOTION_HEADERS, json=payload)
    res.raise_for_status()
    tareas = res.json()["results"]
    # Solo tareas con duración válida
    return [
        {
            "id": t["id"],
            "duracion": t["properties"].get("Duración (mins)", {}).get("number")
        }
        for t in tareas
        if t["properties"].get("Duración (mins)", {}).get("number") is not None
    ]

def update_tarea(tarea_id, inicio=None, fin=None):
    url = f"https://api.notion.com/v1/pages/{tarea_id}"
    props = {}
    props["Inicio"] = {"date": {"start": inicio}} if inicio else {"date": None}
    props["Fin"] = {"date": {"start": fin}} if fin else {"date": None}
    data = {"properties": props}
    res = requests.patch(url, headers=NOTION_HEADERS, json=data)
    res.raise_for_status()

def resetear_tarea(tarea_id):
    update_tarea(tarea_id, inicio=None, fin=None)

@app.post("/automatiza")
def automatiza():
    try:
        tareas = get_tareas_hoy()
        local = ZoneInfo(TIME_ZONE)
        horario = datetime.now(local).replace(hour=8, minute=0, second=0, microsecond=0)
        for tarea in tareas:
            inicio = horario.isoformat()
            fin_dt = horario + timedelta(minutes=tarea["duracion"])
            fin = fin_dt.isoformat()
            update_tarea(tarea["id"], inicio, fin)
            horario = fin_dt
        return JSONResponse({"status": "ok", "tareas_actualizadas": len(tareas)})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/desmarca/{tarea_id}")
def desmarcar_y_actualizar(tarea_id: str):
    try:
        resetear_tarea(tarea_id)
        automatiza()
        return JSONResponse({"status": "ok", "desmarcada": tarea_id})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
