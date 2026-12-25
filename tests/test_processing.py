import duckdb
import pytest

from src.processing.pipeline import (
    gtfs_time_seconds,
    time_expression,
    quality_checks,
    scalar,
)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("00:00:00", 0),
        ("08:30:00", 30600),
        ("23:59:59", 86399),
        ("24:15:00", 87300),
        ("27:30:00", 99000),
        ("1:05:00", 3900),
        ("25:60:00", None),
        ("08:00:60", None),
        ("-1:00:00", None),
        ("invalid", None),
        ("", None),
        (None, None),
    ],
)
def test_gtfs_time(value, expected):
    assert gtfs_time_seconds(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("08:30:00", 30600),
        ("24:15:00", 87300),
        ("27:30:00", 99000),
        ("25:60:00", None),
        ("invalid", None),
        (None, None),
    ],
)
def test_sql_time_conversion(value, expected):
    with duckdb.connect() as con:
        result = con.execute(
            f"""
            SELECT {time_expression("v")}
            FROM (SELECT ?::VARCHAR AS v)
            """,
            [value],
        ).fetchone()[0]

        assert result == expected


@pytest.fixture
def database():
    con = duckdb.connect()

    con.execute("""
        CREATE TABLE stops (
            stop_id VARCHAR,
            stop_lat VARCHAR,
            stop_lon VARCHAR
        )
    """)

    con.execute("""
        CREATE TABLE routes (
            route_id VARCHAR
        )
    """)

    con.execute("""
        CREATE TABLE trips (
            trip_id VARCHAR,
            route_id VARCHAR
        )
    """)

    con.execute("""
        CREATE TABLE stop_times (
            trip_id VARCHAR,
            stop_id VARCHAR,
            stop_sequence VARCHAR
        )
    """)

    con.execute("""
        INSERT INTO stops
        VALUES ('S1', '48.85', '2.35')
    """)

    con.execute("INSERT INTO routes VALUES ('R1')")
    con.execute("INSERT INTO trips VALUES ('T1', 'R1')")

    con.execute("""
        INSERT INTO stop_times
        VALUES ('T1', 'S1', '1')
    """)

    yield con
    con.close()


def test_clean_data(database):
    assert not any(quality_checks(database).values())


def test_duplicate_stop(database):
    database.execute("""
        INSERT INTO stops
        VALUES ('S1', '48.85', '2.35')
    """)

    assert quality_checks(database)[
        "duplicate_stop_ids"
    ] == 1


def test_invalid_coordinates(database):
    database.execute("""
        INSERT INTO stops
        VALUES ('S2', '999', '2.35')
    """)

    assert quality_checks(database)[
        "invalid_stop_coordinates"
    ] == 1


def test_orphan_route(database):
    database.execute("""
        INSERT INTO trips VALUES ('T2', 'UNKNOWN')
    """)

    assert quality_checks(database)[
        "orphan_trip_routes"
    ] == 1


def test_orphan_stop(database):
    database.execute("""
        INSERT INTO stop_times
        VALUES ('T1', 'UNKNOWN', '2')
    """)

    assert quality_checks(database)[
        "orphan_stop_time_stops"
    ] == 1


def test_orphan_trip(database):
    database.execute("""
        INSERT INTO stop_times
        VALUES ('UNKNOWN', 'S1', '2')
    """)

    assert quality_checks(database)[
        "orphan_stop_time_trips"
    ] == 1


def test_duplicate_sequence(database):
    database.execute("""
        INSERT INTO stop_times
        VALUES ('T1', 'S1', '01')
    """)

    assert quality_checks(database)[
        "duplicate_trip_stop_sequences"
    ] == 1


def test_invalid_sequence(database):
    database.execute("""
        INSERT INTO stop_times
        VALUES ('T1', 'S1', '-1')
    """)

    assert quality_checks(database)[
        "invalid_stop_sequences"
    ] == 1


def test_scalar(database):
    assert scalar(
        database,
        "SELECT count(*) FROM stops"
    ) == 1
