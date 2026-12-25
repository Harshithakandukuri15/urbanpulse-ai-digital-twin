import hashlib
import zipfile

import pytest

from src.ingestion.gtfs import (
    find_download_url,
    sha256_file,
    inspect_archive,
    extract_required,
    profile_csv,
    load_config,
)


def test_source_configuration():
    config = load_config()
    assert config["dataset_id"] == "offre-horaires-tc-gtfs-idfm"


def test_required_gtfs_files():
    assert "stop_times.txt" in load_config()["required_files"]


def test_download_url_string():
    url = "https://example.com/gtfs.zip"
    assert find_download_url(url) == url


def test_download_url_object():
    url = "https://example.com/gtfs.zip"
    assert find_download_url({"url": url}) == url


def test_download_url_nested():
    url = "https://example.com/gtfs.zip"
    assert find_download_url([{"url": url}]) == url


def test_reject_insecure_url():
    assert find_download_url("http://example.com") is None


def test_reject_invalid_url():
    assert find_download_url("invalid") is None


def test_sha256(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_bytes(b"UrbanPulse")
    assert sha256_file(path) == hashlib.sha256(b"UrbanPulse").hexdigest()


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def test_archive_inventory(tmp_path):
    path = tmp_path / "gtfs.zip"
    make_zip(path, {"stops.txt": "stop_id\n1\n"})
    result = inspect_archive(path, ["stops.txt"], 10)
    assert result["files"] == ["stops.txt"]


def test_missing_required_file(tmp_path):
    path = tmp_path / "gtfs.zip"
    make_zip(path, {"stops.txt": "stop_id\n1\n"})

    with pytest.raises(ValueError, match="Missing GTFS"):
        inspect_archive(path, ["routes.txt"], 10)


def test_archive_size_limit(tmp_path):
    path = tmp_path / "gtfs.zip"
    make_zip(path, {"stops.txt": "stop_id\n1\n"})

    with pytest.raises(ValueError, match="size limit"):
        inspect_archive(path, ["stops.txt"], 0)


def test_duplicate_archive_names(tmp_path):
    path = tmp_path / "gtfs.zip"
    make_zip(path, {
        "a/stops.txt": "stop_id\n1\n",
        "b/stops.txt": "stop_id\n2\n",
    })

    with pytest.raises(ValueError, match="Duplicate"):
        inspect_archive(path, ["stops.txt"], 10)


def test_extract_required_files(tmp_path):
    path = tmp_path / "gtfs.zip"
    make_zip(path, {
        "folder/stops.txt": "stop_id\n1\n",
        "other.txt": "ignored",
    })

    output = tmp_path / "raw"
    extract_required(path, output, ["stops.txt"])

    assert (output / "stops.txt").exists()
    assert not (output / "other.txt").exists()


def test_csv_profile(tmp_path):
    path = tmp_path / "stops.txt"
    path.write_text("stop_id,stop_name\n1,Paris\n2,Opera\n")

    result = profile_csv(path, ["stop_id", "stop_name"])

    assert result["rows"] == 2
    assert result["malformed_rows"] == 0


def test_csv_missing_columns(tmp_path):
    path = tmp_path / "stops.txt"
    path.write_text("stop_id\n1\n")

    with pytest.raises(ValueError, match="missing columns"):
        profile_csv(path, ["stop_name"])


def test_csv_malformed_rows(tmp_path):
    path = tmp_path / "stops.txt"
    path.write_text("stop_id,stop_name\n1\n")

    result = profile_csv(path, ["stop_id", "stop_name"])
    assert result["malformed_rows"] == 1


def test_csv_empty_data(tmp_path):
    path = tmp_path / "stops.txt"
    path.write_text("stop_id,stop_name\n")

    with pytest.raises(ValueError, match="no data"):
        profile_csv(path, ["stop_id"])
