import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "outputs/master"

app = FastAPI(
    title="UrbanPulse Mobility Intelligence",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_methods=["GET"],
    allow_headers=["*"]
)

MODULES = {
    "geospatial",
    "network",
    "forecasting",
    "simulation",
    "evaluation",
    "monitoring"
}


def read_report(name):
    path = REPORTS / f"{name}.json"

    if not path.is_file():
        raise HTTPException(
            status_code=503,
            detail="Report not available"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


@app.get("/api/v1/health")
def health():
    ready = all(
        (REPORTS / f"{name}.json").exists()
        for name in MODULES
    )

    return {
        "status": "READY" if ready else "NOT_READY",
        "data_scope": "Scheduled transport activity"
    }


@app.get("/api/v1/overview")
def overview():
    geo = read_report("geospatial")
    graph = read_report("network")
    forecast = read_report("forecasting")

    return {
        "stops": geo["valid_coordinates"],
        "nodes": graph["nodes"],
        "edges": graph["edges"],
        "forecast_mae": forecast["mae"],
        "actual_passenger_demand": False
    }


@app.get("/api/v1/reports/{name}")
def report(name: str):
    if name not in MODULES:
        raise HTTPException(
            status_code=404,
            detail="Unknown report"
        )

    return read_report(name)
