# Facility data provenance

## GRID3 Nigeria Health Facilities v3.0

The local development database contains an import of the official GRID3 Nigeria
Health Facilities v3.0 GeoPackage from [HDX](https://data.humdata.org/dataset/a1e3e4bc-3699-4fe1-bd17-b38f4e7108d2).
Attribution: **GRID3 NGA Health Facilities v3.0, GRID3; CC BY 4.0**. The source
license allows reuse with attribution. Source details and the license are listed
in the official [GRID3 data release notes](https://data.humdata.org/dataset/a1e3e4bc-3699-4fe1-bd17-b38f4e7108d2/resource/bcf72796-793b-4b37-90e5-406772d8c54c).

- Resource: `grid3_nga_health_facilities_v3_0.gpkg`
- GeoPackage size: 33,513,472 bytes
- SHA-256: `db66a5536009c8fc39b30b25b80fd7b99e9f54d8baba40f9f29a005e839f81bd`
- Feature layer: `GRID3_NGA_health_facilities_v3_0`
- Coordinate reference system: WGS 84 / EPSG:4326
- Source rows: 41,778
- Rows imported: 35,773
- Rows skipped: 6,005 (6,004 have missing coordinates; one valid-coordinate row
  duplicates a source identifier)
- Coverage: 24 named areas (23 states plus FCT); Lagos is not covered.

The source release notes describe the geographic representation as
non-exhaustive and non-validated. It is a static data release, not a current
facility directory. `functional` source attributes are not treated as live
availability. Imported availability and service capabilities remain `unknown`.
The app does not contact listed facilities. Fictional, simulated Lagos facilities
remain available for the end-to-end demonstration.

The importer checks the local file checksum, layer name, point geometry and CRS;
uses the source's ID/name/type/state/LGA/settlement/latitude/longitude fields;
skips rows without valid coordinates; deterministically drops duplicate IDs;
and upserts source-labelled records. It preserves unknown capability and
availability values and is safe to rerun:

```sh
.venv/bin/python scripts/download_grid3_ranges.py
DATABASE_URL='postgresql+psycopg://community_health_ai@127.0.0.1:5432/community_health_ai' \
  PYTHONPATH=backend .venv/bin/python scripts/import_grid3_facilities.py
```

The GeoPackage stays under ignored `.tools/datasets/`; it is not committed.
Downloaded public facility data does not contain patient information.
