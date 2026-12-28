"""Resumably fetch the public GRID3 Nigeria Health Facilities v4 ArcGIS layer."""

from __future__ import annotations

import hashlib
import json
import os
import ssl
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import certifi

ROOT = Path(__file__).resolve().parents[1]
SERVICE = (
    "https://services3.arcgis.com/BU6Aadhn6tbBEdyk/arcgis/rest/services/"
    "GRID3_NGA_Health_Facilities_v4_0/FeatureServer"
)
ITEM_ID = "9df52e12d0b5422f8f73c44d0dc91f8b"
EXPECTED_COUNT = 70_235
DATASET = ROOT / ".tools/datasets/GRID3_NGA_health_facilities_v4_0.geojson"
CHUNKS = ROOT / ".tools/datasets/grid3-v4-chunks"
CONTEXT = ssl.create_default_context(cafile=certifi.where())


def fetch(url: str, post_data: bytes | None = None) -> dict:
    request = Request(
        url,
        data=post_data,
        headers={"User-Agent": "community-health-ai-research-prototype/1.0"},
    )
    with urlopen(request, context=CONTEXT, timeout=90) as response:
        return json.load(response)


def main() -> None:
    metadata = fetch(f"{SERVICE}/0?f=json")
    if metadata.get("geometryType") != "esriGeometryPoint":
        raise SystemExit("GRID3 v4 service layer is not a point layer")
    fields = {field["name"] for field in metadata.get("fields", [])}
    required = {"OBJECTID", "unique_id", "latitude", "longitude", "state_standard", "facility_name"}
    if required - fields:
        raise SystemExit("GRID3 v4 service is missing the required location fields")

    query = f"{SERVICE}/0/query?"
    ids_result = fetch(query + urlencode({"where": "1=1", "returnIdsOnly": "true", "f": "json"}))
    ids = sorted(ids_result.get("objectIds") or [])
    if len(ids) != EXPECTED_COUNT:
        raise SystemExit(f"GRID3 v4 count changed: expected {EXPECTED_COUNT}, received {len(ids)}")
    coverage_result = fetch(
        query
        + urlencode(
            {
                "where": "1=1",
                "outFields": "state_standard",
                "returnGeometry": "false",
                "returnDistinctValues": "true",
                "f": "json",
            }
        )
    )
    coverage = sorted(
        {
            item["attributes"].get("state_standard")
            for item in coverage_result.get("features", [])
            if item.get("attributes", {}).get("state_standard")
        }
    )
    if len(coverage) != 37 or "Lagos" not in coverage or "FCT, Abuja" not in coverage:
        raise SystemExit(f"GRID3 v4 state/FCT coverage failed validation: {coverage}")

    CHUNKS.mkdir(parents=True, exist_ok=True)
    chunks: list[Path] = []
    for index, offset in enumerate(range(0, len(ids), 1000)):
        page = CHUNKS / f"page-{index:04d}.json"
        expected_ids = ids[offset : offset + 1000]
        if page.is_file():
            try:
                cached = json.loads(page.read_text(encoding="utf-8"))
                valid = {int(item["attributes"]["OBJECTID"]) for item in cached.get("features", [])}
                if valid == set(expected_ids):
                    chunks.append(page)
                    continue
            except (ValueError, KeyError, TypeError, json.JSONDecodeError):
                pass
            page.unlink()
        result = fetch(
            query,
            urlencode(
                {
                    "objectIds": ",".join(map(str, expected_ids)),
                    "outFields": "*",
                    "returnGeometry": "true",
                    "f": "json",
                }
            ).encode(),
        )
        if result.get("error") or len(result.get("features", [])) != len(expected_ids):
            raise SystemExit(
                f"GRID3 v4 page {index} did not return its complete requested feature set"
            )
        temp = page.with_suffix(".json.incomplete")
        temp.write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        os.replace(temp, page)
        chunks.append(page)
        time.sleep(0.1)

    temp_dataset = DATASET.with_suffix(".geojson.incomplete")
    count = 0
    with temp_dataset.open("w", encoding="utf-8") as target:
        header = {
            "type": "FeatureCollection",
            "source_item_id": ITEM_ID,
            "source_record_count": EXPECTED_COUNT,
        }
        target.write(json.dumps(header, separators=(",", ":"))[:-1] + ',"features":[')
        first = True
        for chunk in chunks:
            result = json.loads(chunk.read_text(encoding="utf-8"))
            for feature in result["features"]:
                if not first:
                    target.write(",")
                normalized = {
                    "type": "Feature",
                    "geometry": feature.get("geometry"),
                    "properties": feature["attributes"],
                }
                target.write(
                    json.dumps(normalized, ensure_ascii=False, separators=(",", ":"))
                )
                first = False
                count += 1
        target.write("]}")
    if count != EXPECTED_COUNT:
        temp_dataset.unlink(missing_ok=True)
        raise SystemExit(f"GRID3 v4 assembly count mismatch: {count}")
    os.replace(temp_dataset, DATASET)
    digest = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    print(
        f"GRID3 v4 verified: item={ITEM_ID} records={count} sha256={digest} "
        f"bytes={DATASET.stat().st_size}"
    )
    print(f"Coverage: {len(coverage)} named areas including all 36 states and FCT, Abuja")
    print(f"Dataset: {DATASET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
