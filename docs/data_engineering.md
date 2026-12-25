# UrbanPulse Data Engineering

## Bronze Layer

Original GTFS CSV files downloaded from the official
Ile-de-France Mobilites transport data source.

## Processing Engine

DuckDB performs SQL-based processing with a configured
2 GB memory limit and two execution threads.

## Silver Layer

Five Parquet tables:
- agency
- stops
- routes
- trips
- stop_times

Original identifiers are preserved as strings.
Coordinates are converted into numeric columns.
GTFS schedule times are converted into seconds,
including valid times beyond midnight.

## Quality Controls

Primary identifiers, duplicate keys, coordinate
ranges, stop sequences, foreign-key relationships
and nonempty schedule time formats are checked.

Source and exported row counts must match.
Detected quality issues stop publication of new
processed tables for review.

These checks do not constitute full GTFS certification.

Run:
python -m src.processing.pipeline

Generated databases, Parquet files and execution
reports remain excluded from Git.
