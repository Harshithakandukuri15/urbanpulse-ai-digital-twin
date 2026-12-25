from src.settings import load_settings, project_health


def test_project_name():
    assert load_settings()["project_name"] == "UrbanPulse"


def test_project_version():
    assert load_settings()["version"] == "0.1.0"


def test_project_structure():
    assert project_health()["missing_directories"] == []


def test_project_health():
    assert project_health()["status"] == "READY"


def test_no_paid_api():
    assert load_settings()["paid_api_enabled"] is False


def test_coordinate_system():
    assert load_settings()["coordinate_system"] == "EPSG:4326"
