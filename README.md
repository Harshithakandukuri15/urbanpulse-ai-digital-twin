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
