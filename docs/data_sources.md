# UrbanPulse Data Sources

## Ile-de-France Mobilites GTFS

Provider: Ile-de-France Mobilites

Official resource:
https://transport.data.gouv.fr/resources/80921

Dataset: offre-horaires-tc-gtfs-idfm

Acquisition method:
Manual download from the French national transport
open-data portal after the catalog API returned HTTP 403.

Downloaded filename: IDFM-gtfs.zip

Place the archive at:
data/raw/gtfs/idfm_gtfs.zip

Execute ingestion from the repository root:
python -m src.ingestion.gtfs

The ingestion pipeline validates archive integrity,
required CSV schemas, row counts and SHA-256 checksums.

The dataset represents scheduled transport services,
not actual passenger demand or real-time delays.

Raw datasets and generated artifacts are excluded
from Git. Redistribution permissions must be reviewed
before publishing derived datasets or dashboard snapshots.
