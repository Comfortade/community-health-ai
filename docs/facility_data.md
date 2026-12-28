# Facility data provenance

## GRID3 Nigeria Health Facilities v4.0

The local PostgreSQL/PostGIS development database contains the official GRID3
Nigeria Health Facilities v4.0 layer, listed by GRID3 as an October 2026 release
on its [Nigeria data page](https://grid3.org/geospatial-data-nigeria). The
[official Data Hub record](https://data.grid3.org/datasets/GRID3::grid3-nga-health-facilities-v4-0)
identifies the dataset. Its public ArcGIS feature-service item ID is
`9df52e12d0b5422f8f73c44d0dc91f8b`.

Attribution: **GRID3 NGA Health Facilities v4.0, GRID3/CIESIN; CC BY 4.0**.
The public item license permits reuse with clear attribution. The release covers
all 36 Nigerian states and the FCT. The layer reports 70,235 source features.
The locally downloaded FeatureCollection is 69,134,334 bytes with SHA-256
`0eea1d7a5c44143cac9d82819c2f8d57e6646ab997e2f4784ec5fc9ac2c3eb44`.

- Imported records with valid location/source fields: **58,529**.
- Skipped records without usable coordinates or source identifiers: **11,706**.
- State coverage verified from distinct `state_standard` values: **37 named
  areas, all 36 states plus FCT, Abuja**.
- CRS is WGS 84 longitude/latitude; the source contains explicit latitude and
  longitude attributes.
- Capability fields are not promoted to confirmed services. Availability stays
  `unknown`; no facility was contacted.
- The dataset is a static reference layer. It is not a live directory or proof
  that a facility is open, accepting patients, or suitable for an individual.

GRID3 v3.0 is preserved in the database as a fallback and audit source. Facility
matching prefers v4 records when v4 exists and omits v3 duplicates from matches;
the v3 records are not deleted. The fictional Lagos entries remain clearly
simulated for deterministic demonstrations.

The idempotent fetcher uses the public ArcGIS service in 1,000-record pages,
stores resumable page files in ignored `.tools/datasets/grid3-v4-chunks/`, and
publishes the complete dataset only after count validation. The importer checks
the full-file SHA-256 and FeatureCollection row count before writing source IDs
with the `grid3-v4:` prefix. Re-run with:

```sh
.venv/bin/python scripts/download_grid3_v4.py
PYTHONPATH=backend .venv/bin/python scripts/import_grid3_v4.py
```

Local `.env` database credentials are used by the importer and are never part of
the dataset artifact or Git. The raw dataset and resumable pages remain ignored
under `.tools/`; they are not committed.

## GRID3 Nigeria Health Facilities v3.0 (preserved)

The previous development import remains present as `grid3-v3:` records.
Attribution: **GRID3 NGA Health Facilities v3.0, GRID3; CC BY 4.0**. Its
GeoPackage SHA-256 is
`db66a5536009c8fc39b30b25b80fd7b99e9f54d8baba40f9f29a005e839f81bd`; the
original source had 41,778 rows and 35,773 were imported. Its coverage was 23
states plus FCT and omitted Lagos. Details remain in the source release notes at
[HDX](https://data.humdata.org/dataset/a1e3e4bc-3699-4fe1-bd17-b38f4e7108d2).
