import json
import time
from pathlib import Path
from datetime import datetime, timezone

import duckdb

from src.settings import PROJECT_ROOT


def sql_path(path):
    return "'" + str(path).replace("'", "''") + "'"


def scalar(connection, query):
    return connection.execute(query).fetchone()[0]


def gtfs_time_seconds(value):
    if value is None:
        return None

    parts = value.split(":")

    if len(parts) != 3:
        return None

    try:
        hours, minutes, seconds = map(int, parts)
    except ValueError:
        return None

    if hours < 0 or not 0 <= minutes < 60:
        return None

    if not 0 <= seconds < 60:
        return None

    return hours * 3600 + minutes * 60 + seconds


def quality_checks(connection):
    queries = {
        "missing_stop_ids": """
            SELECT count(*) FROM stops
            WHERE stop_id IS NULL OR trim(stop_id) = ''
        """,
        "duplicate_stop_ids": """
            SELECT coalesce(sum(n - 1), 0)
            FROM (
                SELECT stop_id, count(*) AS n
                FROM stops GROUP BY stop_id
                HAVING count(*) > 1
            )
        """,
        "missing_route_ids": """
            SELECT count(*) FROM routes
            WHERE route_id IS NULL OR trim(route_id) = ''
        """,
        "duplicate_route_ids": """
            SELECT coalesce(sum(n - 1), 0)
            FROM (
                SELECT route_id, count(*) AS n
                FROM routes GROUP BY route_id
                HAVING count(*) > 1
            )
        """,
        "missing_trip_ids": """
            SELECT count(*) FROM trips
            WHERE trip_id IS NULL OR trim(trip_id) = ''
        """,
        "duplicate_trip_ids": """
            SELECT coalesce(sum(n - 1), 0)
            FROM (
                SELECT trip_id, count(*) AS n
                FROM trips GROUP BY trip_id
                HAVING count(*) > 1
            )
        """,
        "invalid_stop_coordinates": """
            SELECT count(*) FROM stops
            WHERE
                (
                    stop_lat IS NOT NULL
                    AND (
                        try_cast(stop_lat AS DOUBLE) IS NULL
                        OR NOT isfinite(try_cast(stop_lat AS DOUBLE))
                        OR try_cast(stop_lat AS DOUBLE)
                            NOT BETWEEN -90 AND 90
                    )
                )
                OR
                (
                    stop_lon IS NOT NULL
                    AND (
                        try_cast(stop_lon AS DOUBLE) IS NULL
                        OR NOT isfinite(try_cast(stop_lon AS DOUBLE))
                        OR try_cast(stop_lon AS DOUBLE)
                            NOT BETWEEN -180 AND 180
                    )
                )
        """,
        "orphan_trip_routes": """
            SELECT count(*) FROM trips t
            WHERE NOT EXISTS (
                SELECT 1 FROM routes r
                WHERE r.route_id = t.route_id
            )
        """,
        "orphan_stop_time_trips": """
            SELECT count(*) FROM stop_times s
            WHERE NOT EXISTS (
                SELECT 1 FROM trips t
                WHERE t.trip_id = s.trip_id
            )
        """,
        "orphan_stop_time_stops": """
            SELECT count(*) FROM stop_times s
            WHERE NOT EXISTS (
                SELECT 1 FROM stops p
                WHERE p.stop_id = s.stop_id
            )
        """,
        "invalid_stop_sequences": """
            SELECT count(*) FROM stop_times
            WHERE stop_sequence IS NULL
                OR NOT regexp_full_match(
                    stop_sequence, '[0-9]+'
                )
                OR try_cast(stop_sequence AS BIGINT) IS NULL
        """,
        "duplicate_trip_stop_sequences": """
            SELECT coalesce(sum(n - 1), 0)
            FROM (
                SELECT trip_id,
                       try_cast(stop_sequence AS BIGINT),
                       count(*) AS n
                FROM stop_times
                GROUP BY 1, 2
                HAVING count(*) > 1
            )
        """
    }

    results = {}

    for name, query in queries.items():
        results[name] = int(scalar(connection, query))
        print(f"{name}: {results[name]:,}", flush=True)

    return results


def time_expression(column):
    return f"""
        CASE
            WHEN regexp_full_match(
                {column},
                '[0-9]+:[0-5][0-9]:[0-5][0-9]'
            )
            THEN try_cast(
                try_cast(split_part({column}, ':', 1) AS HUGEINT)
                    * 3600
                + try_cast(split_part({column}, ':', 2) AS HUGEINT)
                    * 60
                + try_cast(split_part({column}, ':', 3) AS HUGEINT)
                AS BIGINT
            )
            ELSE NULL
        END
    """


def run():
    started = time.perf_counter()

    config = json.loads(
        (PROJECT_ROOT / "config/processing.json")
        .read_text(encoding="utf-8")
    )

    previous = json.loads(
        (PROJECT_ROOT / "outputs/phase02_gtfs_report.json")
        .read_text(encoding="utf-8")
    )

    if previous["status"] != "PASS":
        raise ValueError("Phase 2 report must pass.")

    raw = PROJECT_ROOT / "data/raw/gtfs"
    output = PROJECT_ROOT / "data/processed"
    output.mkdir(parents=True, exist_ok=True)

    temporary = output / "duckdb_temp"
    temporary.mkdir(exist_ok=True)

    database = output / "urbanpulse.duckdb"

    connection = duckdb.connect(str(database))

    try:
        connection.execute(
            "SET memory_limit = '2GB'"
        )
        connection.execute("SET threads = 2")
        connection.execute(
            "SET temp_directory = " + sql_path(temporary)
        )
        connection.execute(
            "SET preserve_insertion_order = false"
        )

        counts = {}

        for table in config["required_tables"]:
            source = raw / f"{table}.txt"

            if not source.is_file():
                raise FileNotFoundError(source)

            print(f"Loading {table}...", flush=True)

            connection.execute(f"""
                CREATE OR REPLACE TABLE {table} AS
                SELECT *
                FROM read_csv(
                    {sql_path(source)},
                    header = true,
                    all_varchar = true,
                    strict_mode = true,
                    delim = ','
                )
            """)

            count = scalar(
                connection,
                f"SELECT count(*) FROM {table}"
            )

            expected = previous["profiles"][
                f"{table}.txt"
            ]["rows"]

            if count != expected:
                raise ValueError(
                    f"Row count mismatch: {table}"
                )

            counts[table] = int(count)
            print(f"{table}: {count:,} rows", flush=True)

        print("Running quality checks...", flush=True)

        checks = quality_checks(connection)

        invalid_times = {}

        for column in ("arrival_time", "departure_time"):
            invalid_times[column] = int(scalar(
                connection,
                f"""
                SELECT count(*) FROM stop_times
                WHERE {column} IS NOT NULL
                    AND trim({column}) <> ''
                    AND ({time_expression(column)}) IS NULL
                """
            ))

        checks["invalid_arrival_times"] = (
            invalid_times["arrival_time"]
        )
        checks["invalid_departure_times"] = (
            invalid_times["departure_time"]
        )

        report = {
            "status": "PASS" if not any(checks.values())
                      else "REVIEW",
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "engine": "DuckDB",
            "duckdb_version": duckdb.__version__,
            "source_archive_sha256": previous[
                "archive_sha256"
            ],
            "memory_limit": config["memory_limit"],
            "threads": config["threads"],
            "row_counts": counts,
            "total_rows": sum(counts.values()),
            "quality_checks": checks,
            "quality_checks_executed": len(checks),
            "quality_checks_passed": sum(
                value == 0 for value in checks.values()
            ),
            "row_count_reconciliation": True,
            "parquet_tables": {},
            "data_scope": "Scheduled transport services",
            "actual_passenger_demand": False,
            "paid_api_calls": 0
        }

        report_path = (
            PROJECT_ROOT / "outputs"
            / "phase03_processing_report.json"
        )

        if any(checks.values()):
            report_path.write_text(
                json.dumps(report, indent=2),
                encoding="utf-8"
            )
            print(json.dumps(report, indent=2))
            raise ValueError(
                "Quality issues require review. "
                "No records silently removed."
            )

        connection.execute(f"""
            CREATE OR REPLACE VIEW typed_stop_times AS
            SELECT *,
                try_cast(stop_sequence AS BIGINT)
                    AS sequence_number,
                {time_expression("arrival_time")}
                    AS arrival_seconds,
                {time_expression("departure_time")}
                    AS departure_seconds
            FROM stop_times
        """)

        connection.execute("""
            CREATE OR REPLACE VIEW typed_stops AS
            SELECT *,
                try_cast(stop_lat AS DOUBLE) AS latitude,
                try_cast(stop_lon AS DOUBLE) AS longitude
            FROM stops
        """)

        for table in config["required_tables"]:
            source_table = {
                "stops": "typed_stops",
                "stop_times": "typed_stop_times"
            }.get(table, table)

            destination = output / f"{table}.parquet"

            if destination.exists():
                destination.unlink()

            print(f"Exporting {table}...", flush=True)

            connection.execute(f"""
                COPY (
                    SELECT * FROM {source_table}
                )
                TO {sql_path(destination)}
                (FORMAT PARQUET, COMPRESSION ZSTD)
            """)

            exported = scalar(
                connection,
                f"""
                SELECT count(*)
                FROM read_parquet({sql_path(destination)})
                """
            )

            if exported != counts[table]:
                raise ValueError(
                    f"Parquet count mismatch: {table}"
                )

            report["parquet_tables"][table] = {
                "rows": int(exported),
                "size_mb": round(
                    destination.stat().st_size / 1024**2, 3
                ),
                "row_count_verified": True
            }

        report["elapsed_seconds"] = round(
            time.perf_counter() - started, 3
        )

        report_path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8"
        )

        print(json.dumps(report, indent=2))

        return report

    finally:
        connection.close()


if __name__ == "__main__":
    run()
