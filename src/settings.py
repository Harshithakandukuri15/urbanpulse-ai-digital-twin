import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_settings():
    path = PROJECT_ROOT / "config" / "project.json"
    return json.loads(path.read_text(encoding="utf-8"))


def project_health():
    settings = load_settings()

    required = [
        "src/ingestion",
        "src/processing",
        "src/geospatial",
        "src/forecasting",
        "src/graph",
        "src/simulation",
        "backend",
        "frontend",
        "data/raw",
        "outputs",
        "tests",
    ]

    missing = [
        name for name in required
        if not (PROJECT_ROOT / name).is_dir()
    ]

    return {
        "project": settings["project_name"],
        "version": settings["version"],
        "status": "READY" if not missing else "INCOMPLETE",
        "missing_directories": missing,
        "paid_api_enabled": settings["paid_api_enabled"],
    }


if __name__ == "__main__":
    print(json.dumps(project_health(), indent=2))
