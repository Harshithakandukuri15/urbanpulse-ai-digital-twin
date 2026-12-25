# UrbanPulse AI Digital Twin

An engineering prototype for scheduled public transport
intelligence in Paris and Ile-de-France.

## Architecture

    Official GTFS archive
          |
    CSV ingestion and integrity checks
          |
    DuckDB SQL quality pipeline
          |
    Parquet tables
          |
    GeoPandas spatial analytics
          |
    NetworkX directed transport graph
          |
    Gradient boosting schedule activity model
          |
    Hypothetical hub disruption scenarios
          |
    Evaluation and execution monitoring
          |
    FastAPI REST service
          |
    React and Recharts dashboard

## Technologies

Python, SQL, DuckDB, Parquet, GeoPandas, NetworkX,
scikit-learn, FastAPI, React, Vite, Recharts,
Pytest and Playwright.

## Local execution

Create a Python 3.11 virtual environment and install
requirements.txt.

Download the official GTFS archive and place it at
data/raw/gtfs/idfm_gtfs.zip.

From the repository root:

    python -m src.ingestion.gtfs
    python -m src.processing.pipeline
    python -m scripts.master_pipeline
    python -m pytest tests -q

Start the API:

    python -m uvicorn backend.main:app --port 8000

In a second terminal:

    cd frontend
    npm install
    npm run dev

## Recorded demonstration

Generate local aggregate snapshots:

    python scripts/export_demo.py

Set VITE_PUBLIC_DEMO=true when building the frontend.

Review dataset licensing and publication permissions
before making snapshots or the website public.

## Limitations

The input contains scheduled services, not measured
passenger demand or real-time vehicle positions.

Forecasting uses a held-out schedule-hour evaluation,
not future-date validation. The model is compared
against a route-average baseline.

Disruption scenarios remove graph hubs hypothetically.
They do not estimate observed passenger delays.

The geospatial view is a coordinate distribution,
not a full interactive geographic basemap.

The API is a local read-only prototype without
production authentication or rate limiting.

No paid API services are required.

## Author

Harshitha Kandukuri
Data Engineering and Artificial Intelligence
ESILV, Paris


<!-- ENGINEERING_RESULTS_START -->

## Verified Engineering Results

| Capability | Result |
|---|---:|
| Valid transport stop coordinates | 53,708 |
| Spatial grid cells | 4,980 |
| Graph nodes | 35,594 |
| Directed edges | 54,443 |
| Scheduled connection occurrences | 13,818,108 |
| Evaluation checks | 8/8 |
| RMSE improvement over baseline | 11.74% |
| MAE change versus baseline | +2.52% |

See [Engineering Results](docs/engineering_results.md)
for the full evaluation and limitations.

## System Architecture

```mermaid
flowchart TD
    A[Official IDFM GTFS Archive] --> B[Ingestion and Integrity]
    B --> C[DuckDB SQL Quality Pipeline]
    C --> D[Parquet Silver Layer]
    D --> E[GeoPandas Spatial Analytics]
    D --> F[NetworkX Transport Graph]
    D --> G[Gradient Boosting Model]
    F --> H[Disruption Simulation]
    E --> I[Evaluation and Monitoring]
    G --> I
    H --> I
    I --> J[FastAPI REST Backend]
    J --> K[React Analytics Dashboard]
    I --> L[Aggregate Demo Export]
    L --> M[Static Deployment Preparation]
```

<!-- ENGINEERING_RESULTS_END -->
