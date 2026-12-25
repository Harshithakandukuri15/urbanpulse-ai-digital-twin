import json
import time
import hashlib
from pathlib import Path
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
import networkx as nx
import geopandas as gpd
import joblib

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.settings import PROJECT_ROOT

ROOT = PROJECT_ROOT
DATA = ROOT / "data/processed"
OUT = ROOT / "outputs/master"
FEATURES = ROOT / "data/features"
MODELS = ROOT / "models"

for folder in (OUT, FEATURES, MODELS):
    folder.mkdir(parents=True, exist_ok=True)


def save(name, value):
    path = OUT / f"{name}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(value, indent=2, allow_nan=False),
        encoding="utf-8"
    )
    temporary.replace(path)


def load(name):
    return json.loads(
        (OUT / f"{name}.json").read_text(encoding="utf-8")
    )


def connection():
    con = duckdb.connect()
    con.execute("SET memory_limit='2GB'")
    con.execute("SET threads=2")

    for name in (
        "agency", "stops", "routes", "trips", "stop_times"
    ):
        path = str(DATA / f"{name}.parquet").replace("'", "''")
        con.execute(
            f"CREATE VIEW {name} AS "
            f"SELECT * FROM read_parquet('{path}')"
        )

    return con


def phase4():
    with connection() as con:
        stops = con.execute("""
            SELECT stop_id, stop_name, latitude, longitude
            FROM stops
            WHERE latitude BETWEEN -90 AND 90
              AND longitude BETWEEN -180 AND 180
        """).df()

        total = con.execute(
            "SELECT count(*) FROM stops"
        ).fetchone()[0]

    if stops.empty:
        raise ValueError("No valid geospatial records.")

    geo = gpd.GeoDataFrame(
        stops,
        geometry=gpd.points_from_xy(
            stops.longitude, stops.latitude
        ),
        crs="EPSG:4326"
    ).to_crs("EPSG:2154")

    geo["x"] = geo.geometry.x
    geo["y"] = geo.geometry.y

    geo["grid_x"] = np.floor(geo.x / 1000).astype(int)
    geo["grid_y"] = np.floor(geo.y / 1000).astype(int)

    cells = geo.groupby(
        ["grid_x", "grid_y"]
    ).size().reset_index(name="stop_count")

    cells = cells.sort_values(
        "stop_count", ascending=False
    )

    points = geo.to_crs("EPSG:4326")

    sample = points.sample(
        min(2000, len(points)),
        random_state=42
    )

    geo.drop(columns="geometry").to_csv(
        FEATURES / "spatial_stops.csv",
        index=False
    )

    save("geospatial", {
        "status": "PASS",
        "total_stops": int(total),
        "valid_coordinates": int(len(geo)),
        "excluded_coordinates": int(total-len(geo)),
        "coordinate_system": "EPSG:2154",
        "grid_resolution_meters": 1000,
        "occupied_cells": int(len(cells)),
        "top_cells": cells.head(20).to_dict("records"),
        "points": sample[
            ["latitude", "longitude"]
        ].to_dict("records"),
        "point_sample_size": int(len(sample)),
        "scope": "Transport stop locations"
    })


def phase5():
    with connection() as con:
        edges = con.execute("""
            WITH ordered AS (
                SELECT trip_id, stop_id,
                    lead(stop_id) OVER (
                        PARTITION BY trip_id
                        ORDER BY sequence_number
                    ) AS next_stop
                FROM stop_times
            )
            SELECT stop_id AS source,
                   next_stop AS target,
                   count(*) AS frequency
            FROM ordered
            WHERE next_stop IS NOT NULL
              AND stop_id <> next_stop
            GROUP BY 1, 2
        """).df()

        nodes = con.execute("""
            SELECT DISTINCT stop_id
            FROM stop_times
            WHERE stop_id IS NOT NULL
        """).df()

    graph = nx.DiGraph()
    graph.add_nodes_from(nodes.stop_id.tolist())

    for row in edges.itertuples(index=False):
        graph.add_edge(
            row.source,
            row.target,
            frequency=int(row.frequency)
        )

    if graph.number_of_edges() == 0:
        raise ValueError("Empty transport graph.")

    centrality = nx.pagerank(
        graph,
        weight="frequency",
        max_iter=500
    )

    ranked = sorted(
        centrality.items(),
        key=lambda item: item[1],
        reverse=True
    )

    components = sorted(
        nx.weakly_connected_components(graph),
        key=len,
        reverse=True
    )

    nx.write_graphml(
        graph,
        FEATURES / "transport.graphml"
    )

    save("network", {
        "status": "PASS",
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "directed": True,
        "weak_components": len(components),
        "largest_component": len(components[0]),
        "scheduled_connections": int(
            edges.frequency.sum()
        ),
        "top_hubs": [
            {
                "stop_id": str(node),
                "pagerank": float(score),
                "degree": int(graph.degree(node))
            }
            for node, score in ranked[:20]
        ],
        "weight_definition":
            "Scheduled consecutive-stop occurrences"
    })


def phase6():
    with connection() as con:
        frame = con.execute("""
            SELECT
                t.route_id,
                floor(s.departure_seconds / 3600)::INTEGER
                    AS hour,
                count(*) AS activity
            FROM stop_times s
            JOIN trips t USING (trip_id)
            WHERE s.departure_seconds IS NOT NULL
              AND s.departure_seconds >= 0
            GROUP BY 1, 2
            ORDER BY 1, 2
        """).df()

    if len(frame) < 100:
        raise ValueError("Insufficient forecasting observations.")

    frame["hour_sin"] = np.sin(
        2*np.pi*frame.hour/24
    )
    frame["hour_cos"] = np.cos(
        2*np.pi*frame.hour/24
    )

    cutoff = int(frame.hour.quantile(0.8))

    train = frame[frame.hour < cutoff].copy()
    test = frame[frame.hour >= cutoff].copy()

    if train.empty or test.empty:
        raise ValueError("Invalid hour-based evaluation split.")

    averages = train.groupby(
        "route_id"
    ).activity.mean()

    fallback = float(train.activity.mean())

    for subset in (train, test):
        subset["route_average"] = subset.route_id.map(
            averages
        ).fillna(fallback)

    columns = [
        "hour",
        "hour_sin",
        "hour_cos",
        "route_average"
    ]

    model = HistGradientBoostingRegressor(
        max_iter=100,
        max_leaf_nodes=15,
        learning_rate=0.08,
        random_state=42
    )

    model.fit(
        train[columns],
        np.log1p(train.activity)
    )

    predicted = np.maximum(
        0,
        np.expm1(model.predict(test[columns]))
    )

    baseline = test.route_average.to_numpy()

    test["prediction"] = predicted
    test["baseline"] = baseline

    joblib.dump(
        {"model": model, "features": columns},
        MODELS / "scheduled_activity.joblib"
    )

    test.to_csv(
        FEATURES / "forecast_evaluation.csv",
        index=False
    )

    hourly = test.groupby("hour")[
        ["activity", "prediction", "baseline"]
    ].sum().reset_index()

    save("forecasting", {
        "status": "PASS",
        "model": "Histogram Gradient Boosting",
        "target": "Scheduled stop departures",
        "train_observations": len(train),
        "test_observations": len(test),
        "holdout_start_hour": cutoff,
        "mae": float(
            mean_absolute_error(test.activity, predicted)
        ),
        "rmse": float(np.sqrt(
            mean_squared_error(test.activity, predicted)
        )),
        "baseline_mae": float(
            mean_absolute_error(test.activity, baseline)
        ),
        "baseline_rmse": float(np.sqrt(
            mean_squared_error(test.activity, baseline)
        )),
        "hourly": hourly.to_dict("records"),
        "actual_passenger_demand": False,
        "future_date_validation": False,
        "evaluation_scope":
            "Held-out schedule hours, not future passenger demand"
    })


def phase7():
    graph = nx.read_graphml(
        FEATURES / "transport.graphml"
    )

    network = load("network")

    hubs = [
        row["stop_id"]
        for row in network["top_hubs"]
    ]

    original_edges = graph.number_of_edges()

    original_weight = sum(
        int(data["frequency"])
        for _, _, data in graph.edges(data=True)
    )

    scenarios = []

    for count in (1, 3, 5, 10):
        disrupted = graph.copy()
        disrupted.remove_nodes_from(hubs[:count])

        remaining_weight = sum(
            int(data["frequency"])
            for _, _, data in disrupted.edges(data=True)
        )

        largest = max(
            (
                len(component)
                for component in
                nx.weakly_connected_components(disrupted)
            ),
            default=0
        )

        scenarios.append({
            "closed_hubs": count,
            "remaining_nodes": disrupted.number_of_nodes(),
            "remaining_edges": disrupted.number_of_edges(),
            "removed_edges":
                original_edges-disrupted.number_of_edges(),
            "scheduled_connection_loss_pct":
                100*(original_weight-remaining_weight)
                / max(original_weight, 1),
            "largest_component": largest
        })

    save("simulation", {
        "status": "PASS",
        "scenario_type": "Hypothetical hub closures",
        "scenarios": scenarios,
        "actual_disruptions_observed": False,
        "passenger_impact_estimated": False
    })


def phase8():
    geo = load("geospatial")
    graph = load("network")
    forecast = load("forecasting")
    simulation = load("simulation")

    checks = {
        "valid_geospatial_records":
            geo["valid_coordinates"] > 0,
        "nonempty_network":
            graph["nodes"] > 0 and graph["edges"] > 0,
        "forecast_holdout":
            forecast["test_observations"] > 0,
        "finite_mae":
            bool(np.isfinite(forecast["mae"])),
        "finite_rmse":
            bool(np.isfinite(forecast["rmse"])),
        "simulation_count":
            len(simulation["scenarios"]) == 4,
        "bounded_simulation_losses":
            all(
                0 <= row["scheduled_connection_loss_pct"] <= 100
                for row in simulation["scenarios"]
            ),
        "no_passenger_demand_claim":
            not forecast["actual_passenger_demand"]
    }

    report = {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "checks_passed": sum(checks.values()),
        "checks_total": len(checks),
        "model_beats_baseline":
            forecast["mae"] < forecast["baseline_mae"],
        "forecast_mae": forecast["mae"],
        "baseline_mae": forecast["baseline_mae"],
        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "paid_api_calls": 0
    }

    save("evaluation", report)

    if not all(checks.values()):
        raise ValueError("Evaluation checks failed.")


PHASES = [
    (4, "geospatial", phase4, ["spatial_stops.csv"]),
    (5, "network", phase5, ["transport.graphml"]),
    (6, "forecasting", phase6, ["forecast_evaluation.csv"]),
    (7, "simulation", phase7, []),
    (8, "evaluation", phase8, [])
]


def fingerprint():
    digest = hashlib.sha256()
    digest.update(Path(__file__).read_bytes())

    for path in sorted(DATA.glob("*.parquet")):
        with path.open("rb") as stream:
            for chunk in iter(
                lambda: stream.read(1024*1024), b""
            ):
                digest.update(chunk)

    return digest.hexdigest()


def run():
    signature = fingerprint()

    checkpoint = OUT / "checkpoints.json"

    state = (
        json.loads(checkpoint.read_text(encoding="utf-8"))
        if checkpoint.exists() else {}
    )

    if state.get("fingerprint") != signature:
        state = {
            "fingerprint": signature,
            "completed": {}
        }

    rerun = False

    for number, name, function, artifacts in PHASES:
        valid = (
            name in state["completed"]
            and (OUT / f"{name}.json").exists()
            and all(
                (FEATURES / artifact).exists()
                for artifact in artifacts
            )
        )

        if name == "forecasting":
            valid = valid and (
                MODELS / "scheduled_activity.joblib"
            ).exists()

        if valid:
            valid = load(name).get("status") == "PASS"

        if valid and not rerun:
            print(
                f"PHASE {number}: checkpoint verified",
                flush=True
            )
            continue

        rerun = True

        for _, later, _, _ in PHASES:
            if later == name:
                break

        index = [item[1] for item in PHASES].index(name)

        for item in PHASES[index:]:
            state["completed"].pop(item[1], None)

        save("checkpoints", state)

        started = time.perf_counter()

        print(
            f"PHASE {number}: {name.upper()}",
            flush=True
        )

        function()

        state["completed"][name] = {
            "status": "PASS",
            "elapsed_seconds": round(
                time.perf_counter()-started, 3
            )
        }

        save("checkpoints", state)

        print(
            f"PHASE {number}: PASS",
            flush=True
        )

    save("monitoring", {
        "status": "PASS",
        "phases": state["completed"],
        "total_compute_seconds": sum(
            row["elapsed_seconds"]
            for row in state["completed"].values()
        )
    })


if __name__ == "__main__":
    run()
