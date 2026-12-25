import json
from pathlib import Path

import networkx as nx
from fastapi.testclient import TestClient

from backend.main import app

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "READY"


def test_overview():
    response = client.get("/api/v1/overview")
    assert response.status_code == 200
    assert response.json()["nodes"] > 0
    assert not response.json()["actual_passenger_demand"]


def test_reports():
    for name in (
        "geospatial", "network", "forecasting",
        "simulation", "evaluation", "monitoring"
    ):
        response = client.get(f"/api/v1/reports/{name}")
        assert response.status_code == 200
        assert response.json()["status"] == "PASS"


def test_unknown_report():
    assert client.get(
        "/api/v1/reports/unknown"
    ).status_code == 404


def test_graph_artifact():
    graph = nx.read_graphml(
        ROOT / "data/features/transport.graphml"
    )

    report = client.get(
        "/api/v1/reports/network"
    ).json()

    assert graph.number_of_nodes() == report["nodes"]
    assert graph.number_of_edges() == report["edges"]
    assert graph.is_directed()


def test_forecast_scope():
    report = client.get(
        "/api/v1/reports/forecasting"
    ).json()

    assert report["mae"] >= 0
    assert report["rmse"] >= 0
    assert report["test_observations"] > 0
    assert not report["actual_passenger_demand"]
    assert not report["future_date_validation"]


def test_simulation_monotonicity():
    report = client.get(
        "/api/v1/reports/simulation"
    ).json()

    losses = [
        row["scheduled_connection_loss_pct"]
        for row in report["scenarios"]
    ]

    assert losses == sorted(losses)


def test_evaluation():
    report = client.get(
        "/api/v1/reports/evaluation"
    ).json()

    assert all(report["checks"].values())


def test_checkpoints():
    state = json.loads(
        (ROOT / "outputs/master/checkpoints.json")
        .read_text(encoding="utf-8")
    )

    assert len(state["completed"]) == 5
