import json
from pathlib import Path

root = Path.cwd()
source = root / "outputs/master"
target = root / "frontend/public/demo"
target.mkdir(parents=True, exist_ok=True)

names = [
    "geospatial", "network", "forecasting",
    "simulation", "evaluation", "monitoring"
]

for name in names:
    data = json.loads(
        (source / f"{name}.json")
        .read_text(encoding="utf-8")
    )

    if name == "geospatial":
        data["points"] = []
        data["top_cells"] = []
        data["point_sample_size"] = 0

    if name == "network":
        for hub in data["top_hubs"]:
            hub.pop("stop_id", None)

    data["publication_scope"] = (
        "Recorded aggregate demonstration; "
        "publication permissions require review"
    )

    (target / f"{name}.json").write_text(
        json.dumps(data, indent=2, allow_nan=False),
        encoding="utf-8"
    )

print("PASS: Six aggregate demo reports generated.")
