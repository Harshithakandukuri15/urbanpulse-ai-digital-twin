import csv
import hashlib
import io
import json
import shutil
import time
import zipfile

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from src.settings import PROJECT_ROOT


def load_config():
    path = PROJECT_ROOT / "config" / "sources.json"
    return json.loads(path.read_text(encoding="utf-8"))["gtfs"]


def find_download_url(value):
    if isinstance(value, str):
        parsed = urlparse(value)
        if parsed.scheme == "https" and parsed.netloc:
            return value
    elif isinstance(value, dict):
        for key in ("url", "download_url", "href"):
            if key in value:
                result = find_download_url(value[key])
                if result:
                    return result
    elif isinstance(value, list):
        for item in value:
            result = find_download_url(item)
            if result:
                return result
    return None


def discover_url(config):
    response = requests.get(
        config["catalog_url"],
        params={"limit": 1},
        timeout=60,
    )
    response.raise_for_status()

    records = response.json().get("results", [])

    if not records:
        raise ValueError("No GTFS catalog records returned.")

    url = find_download_url(records[0].get("url"))

    if not url:
        raise ValueError(
            "Catalog did not provide a usable download URL."
        )

    return url


def sha256_file(path):
    digest = hashlib.sha256()

    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def download_archive(url, target, config):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".part")

    limit = config["maximum_download_mb"] * 1024 * 1024
    downloaded = 0
    last_progress = 0

    try:
        with requests.get(
            url,
            stream=True,
            timeout=(30, config["timeout_seconds"]),
        ) as response:
            response.raise_for_status()

            if urlparse(response.url).scheme != "https":
                raise ValueError("Insecure download redirect.")

            with open(temporary, "wb") as stream:
                for chunk in response.iter_content(1024 * 1024):
                    if not chunk:
                        continue

                    downloaded += len(chunk)

                    if downloaded > limit:
                        raise ValueError("Download size limit exceeded.")

                    stream.write(chunk)

                    if downloaded - last_progress >= 25 * 1024 * 1024:
                        print(
                            f"Downloaded: {downloaded / 1024**2:.1f} MB",
                            flush=True,
                        )
                        last_progress = downloaded

        if not zipfile.is_zipfile(temporary):
            raise ValueError("Downloaded file is not a ZIP archive.")

        temporary.replace(target)

    finally:
        if temporary.exists():
            temporary.unlink()

    return downloaded


def inspect_archive(path, required_files, max_uncompressed_mb):
    with zipfile.ZipFile(path) as archive:
        members = {}

        for item in archive.infolist():
            if item.is_dir():
                continue

            name = Path(item.filename).name

            if name in members:
                raise ValueError(f"Duplicate archive filename: {name}")

            members[name] = item

        missing = sorted(set(required_files) - set(members))

        if missing:
            raise ValueError(f"Missing GTFS files: {missing}")

        total_bytes = sum(item.file_size for item in members.values())

        if total_bytes > max_uncompressed_mb * 1024**2:
            raise ValueError("Uncompressed archive exceeds size limit.")

        corrupted = archive.testzip()

        if corrupted:
            raise ValueError(f"Corrupted archive member: {corrupted}")

        return {
            "files": sorted(members),
            "uncompressed_bytes": total_bytes,
        }


def extract_required(path, destination, required_files):
    destination.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            name = Path(item.filename).name

            if name not in required_files:
                continue

            target = destination / name

            with archive.open(item) as source:
                with open(target, "wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)


def profile_csv(path, required_columns):
    rows = 0
    malformed = 0

    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)

        columns = reader.fieldnames or []

        missing = sorted(set(required_columns) - set(columns))

        if missing:
            raise ValueError(f"{path.name}: missing columns {missing}")

        for row in reader:
            rows += 1

            if None in row or any(value is None for value in row.values()):
                malformed += 1

    if rows == 0:
        raise ValueError(f"{path.name} contains no data.")

    return {
        "rows": rows,
        "columns": columns,
        "malformed_rows": malformed,
        "size_bytes": path.stat().st_size,
    }


SCHEMAS = {
    "agency.txt": ["agency_name"],
    "stops.txt": [
        "stop_id", "stop_name", "stop_lat", "stop_lon"
    ],
    "routes.txt": ["route_id", "route_type"],
    "trips.txt": ["route_id", "service_id", "trip_id"],
    "stop_times.txt": [
        "trip_id", "stop_id", "stop_sequence",
        "arrival_time", "departure_time"
    ],
}


def run():
    started = time.perf_counter()
    config = load_config()

    raw = PROJECT_ROOT / "data" / "raw" / "gtfs"
    archive_path = raw / "idfm_gtfs.zip"

    print("Discovering official GTFS download URL...", flush=True)

    if archive_path.is_file():
        print("Using existing local GTFS archive...", flush=True)
        size = archive_path.stat().st_size
    else:
        url = discover_url(config)
        print("Downloading official GTFS archive...", flush=True)
        size = download_archive(url, archive_path, config)

    print("Validating ZIP integrity...", flush=True)

    inventory = inspect_archive(
        archive_path,
        config["required_files"],
        config["maximum_uncompressed_mb"],
    )

    optional = [
        name for name in (
            "calendar.txt",
            "calendar_dates.txt",
            "transfers.txt",
            "shapes.txt",
            "stop_extensions.txt",
            "pathways.txt",
            "frequencies.txt",
            "feed_info.txt",
        )
        if name in inventory["files"]
    ]

    extract_required(
        archive_path,
        raw,
        config["required_files"] + optional,
    )

    profiles = {}

    for name, columns in SCHEMAS.items():
        print(f"Profiling {name}...", flush=True)

        profiles[name] = profile_csv(raw / name, columns)

        print(
            f"{name}: {profiles[name]['rows']:,} rows",
            flush=True,
        )

    malformed = sum(
        item["malformed_rows"] for item in profiles.values()
    )

    report = {
        "status": "PASS" if malformed == 0 else "REVIEW",
        "provider": config["provider"],
        "dataset_id": config["dataset_id"],
        "source_page": config["source_page"],
        "license": config["license"],
        "downloaded_at": datetime.now(timezone.utc).isoformat(),
        "archive_sha256": sha256_file(archive_path),
        "download_size_mb": round(size / 1024**2, 3),
        "archive_integrity_verified": True,
        "archive_files": inventory["files"],
        "optional_files_extracted": optional,
        "uncompressed_size_mb": round(
            inventory["uncompressed_bytes"] / 1024**2, 3
        ),
        "profiles": profiles,
        "total_profiled_rows": sum(
            item["rows"] for item in profiles.values()
        ),
        "malformed_rows": malformed,
        "data_scope": "Scheduled transport services",
        "actual_passenger_demand": False,
        "real_time_data": False,
        "paid_api_calls": 0,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }

    output = PROJECT_ROOT / "outputs"
    output.mkdir(exist_ok=True)

    report_path = output / "phase02_gtfs_report.json"

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))

    if malformed:
        raise ValueError("Malformed CSV rows require review.")

    return report


if __name__ == "__main__":
    run()
