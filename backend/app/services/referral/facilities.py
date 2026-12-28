"""Synthetic-safe facility import, spatial search and route abstraction."""

import csv
import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import httpx
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Facility, FacilityAvailability


@dataclass(frozen=True)
class FacilityCsvMapping:
    """Column mapping for a permitted, user-provided registry CSV export."""

    columns: dict[str, str]
    data_source: str


def import_facility_csv(
    database: Session,
    path: Path,
    mapping: FacilityCsvMapping,
    *,
    access_authorized: bool,
) -> tuple[int, list[str]]:
    """Idempotently upsert mapped rows; callers must attest source permission."""
    if not access_authorized:
        raise PermissionError("confirm permitted registry access before importing")
    required = {"external_id", "name", "facility_type", "latitude", "longitude", "address"}
    if required - mapping.columns.keys() or not mapping.data_source.strip():
        raise ValueError("CSV mapping must include required fields and a source label")
    count = 0
    errors: list[str] = []
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row_number, row in enumerate(csv.DictReader(source), start=2):
            try:
                value = lambda key: row[mapping.columns[key]].strip()  # noqa: E731
                lat, lon = float(value("latitude")), float(value("longitude"))
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError("coordinates out of range")
                external_id = value("external_id")
                record = database.scalar(
                    select(Facility).where(Facility.external_id == external_id)
                )
                if record is None:
                    record = Facility(
                        external_id=external_id,
                        name=value("name"),
                        facility_type=value("facility_type"),
                        latitude=lat,
                        longitude=lon,
                        address=value("address"),
                        data_source=mapping.data_source,
                        is_simulated=False,
                    )
                record.name = value("name")
                record.facility_type = value("facility_type")
                record.latitude = lat
                record.longitude = lon
                record.address = value("address")
                record.data_source = mapping.data_source
                record.last_verified_at = datetime.now(UTC)
                database.add(record)
                count += 1
            except (KeyError, ValueError) as exc:
                errors.append(f"row {row_number}: invalid mapped facility data ({exc})")
    database.commit()
    return count, errors


def import_grid3_geopackage(
    database: Session,
    path: Path,
    *,
    data_source: str,
    access_authorized: bool,
) -> tuple[int, list[str]]:
    """Idempotently import the attributed GRID3 v3.0 point layer.

    Coordinates come from its documented latitude/longitude columns; no GIS
    extension or interpretation of geometry blobs is required. The dataset's
    capability and operational fields are intentionally not promoted to
    real-time availability or clinical capability claims.
    """
    if not access_authorized:
        raise PermissionError("confirm permitted GRID3 access before importing")
    if not data_source.strip():
        raise ValueError("GRID3 import requires an attributed source label")

    table_name = "GRID3_NGA_health_facilities_v3_0"
    with sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True) as source:
        content = source.execute(
            "SELECT data_type, srs_id FROM gpkg_contents WHERE table_name = ?",
            (table_name,),
        ).fetchone()
        geometry = source.execute(
            "SELECT geometry_type_name, srs_id FROM gpkg_geometry_columns WHERE table_name = ?",
            (table_name,),
        ).fetchone()
        if content != ("features", 4326) or geometry != ("POINT", 4326):
            raise ValueError("expected the GRID3 v3.0 WGS84 point feature layer")

        columns = {
            item[1] for item in source.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        }
        required = {
            "unique_id",
            "facility_name",
            "facility_type",
            "latitude",
            "longitude",
            "state_standard",
            "lga_standard",
            "settlement_name",
        }
        if required - columns:
            raise ValueError("GRID3 v3.0 layer is missing required facility columns")

        cursor = source.execute(
            f"SELECT unique_id, facility_name, facility_type, latitude, longitude, "
            f'state_standard, lga_standard, settlement_name FROM "{table_name}" '
            "ORDER BY unique_id, (latitude IS NULL OR longitude IS NULL), rowid"
        )
        imported = 0
        processed_rows = 0
        seen_ids: set[str] = set()
        errors: list[str] = []
        while rows := cursor.fetchmany(500):
            normalized: list[tuple[str, str, str, float, float, str]] = []
            for row_number, row in enumerate(rows, start=processed_rows + 1):
                try:
                    source_id = str(row[0] or "").strip()
                    external_id = f"grid3-v3:{source_id}"
                    name = str(row[1] or "").strip()
                    facility_type = str(row[2] or "").strip() or "health facility"
                    latitude, longitude = float(row[3]), float(row[4])
                    if not source_id or not name:
                        raise ValueError
                    if not (
                        math.isfinite(latitude)
                        and math.isfinite(longitude)
                        and -90 <= latitude <= 90
                        and -180 <= longitude <= 180
                    ):
                        raise ValueError
                    if source_id in seen_ids:
                        errors.append(f"GRID3 row {row_number}: duplicate source ID skipped")
                        continue
                    address = ", ".join(
                        str(value).strip() for value in row[5:8] if value and str(value).strip()
                    )
                    normalized.append(
                        (external_id, name, facility_type, latitude, longitude, address)
                    )
                    seen_ids.add(source_id)
                except (TypeError, ValueError):
                    errors.append(f"GRID3 row {row_number}: invalid facility fields")
            processed_rows += len(rows)

            if not normalized:
                continue
            ids = [item[0] for item in normalized]
            existing = {
                item.external_id: item
                for item in database.scalars(select(Facility).where(Facility.external_id.in_(ids)))
            }
            for external_id, name, facility_type, lat, lon, address in normalized:
                record = existing.get(external_id)
                if record is None:
                    record = Facility(
                        external_id=external_id,
                        name=name,
                        facility_type=facility_type,
                        latitude=lat,
                        longitude=lon,
                        address=address,
                        capabilities={},
                        emergency_services="unknown",
                        availability=FacilityAvailability.UNKNOWN,
                        data_source=data_source,
                        is_simulated=False,
                    )
                else:
                    record.name = name
                    record.facility_type = facility_type
                    record.latitude = lat
                    record.longitude = lon
                    record.address = address
                    record.data_source = data_source
                database.add(record)
                imported += 1
        database.commit()
    return imported, errors


def import_grid3_v4_json(
    database: Session,
    path: Path,
    *,
    data_source: str,
    access_authorized: bool,
) -> tuple[int, list[str]]:
    """Import the verified official GRID3 Nigeria v4 ArcGIS feature export.

    The import accepts only a complete FeatureCollection with source IDs and
    latitude/longitude attributes. Missing-coordinate rows are retained in the
    source artifact and reported as skipped here because the facility table is
    spatial. GRID3 service and availability fields are not promoted to current
    operational or clinical capability claims.
    """
    if not access_authorized:
        raise PermissionError("confirm permitted GRID3 access before importing")
    if not data_source.strip():
        raise ValueError("GRID3 import requires an attributed source label")

    with path.open(encoding="utf-8") as source:
        payload = json.load(source)
    if not isinstance(payload, dict):
        raise ValueError("expected a complete GRID3 v4 GeoJSON FeatureCollection")
    features = payload.get("features")
    if payload.get("type") != "FeatureCollection" or not isinstance(features, list):
        raise ValueError("expected a complete GRID3 v4 GeoJSON FeatureCollection")
    if payload.get("source_record_count") != len(features):
        raise ValueError("GRID3 v4 feature count does not match its verified source count")

    imported = 0
    errors: list[str] = []
    seen_ids: set[str] = set()
    existing = {
        record.external_id.removeprefix("grid3-v4:"): record
        for record in database.scalars(
            select(Facility).where(Facility.external_id.like("grid3-v4:%"))
        )
    }
    for row_number, feature in enumerate(features, start=1):
        props = feature.get("properties") or {}
        try:
            source_id = str(props.get("unique_id") or "").strip()
            name = str(props.get("facility_name") or "").strip()
            latitude = float(props["latitude"])
            longitude = float(props["longitude"])
            if not source_id or not name or source_id in seen_ids:
                raise ValueError
            if not (
                math.isfinite(latitude)
                and math.isfinite(longitude)
                and -90 <= latitude <= 90
                and -180 <= longitude <= 180
            ):
                raise ValueError
            seen_ids.add(source_id)
        except (KeyError, TypeError, ValueError):
            errors.append(f"GRID3 v4 row {row_number}: missing, duplicate or invalid fields")
            continue

        external_id = f"grid3-v4:{source_id}"
        address = ", ".join(
            str(props.get(key) or "").strip()
            for key in ("state_standard", "lga_standard", "settlement_name")
            if str(props.get(key) or "").strip()
        )
        record = existing.get(source_id)
        if record is None:
            record = Facility(
                external_id=external_id,
                name=name,
                facility_type=str(props.get("facility_type") or "health facility"),
                latitude=latitude,
                longitude=longitude,
                address=address,
                capabilities={},
                emergency_services="unknown",
                availability=FacilityAvailability.UNKNOWN,
                data_source=data_source,
                is_simulated=False,
            )
            existing[source_id] = record
        else:
            record.name = name
            record.facility_type = str(props.get("facility_type") or "health facility")
            record.latitude = latitude
            record.longitude = longitude
            record.address = address
            record.data_source = data_source
        database.add(record)
        imported += 1
        if imported % 1000 == 0:
            database.flush()
    database.commit()
    return imported, errors


@dataclass(frozen=True)
class RouteEstimate:
    distance_meters: float
    duration_seconds: float
    source: str
    simulated: bool


class RoutingProvider(Protocol):
    def route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        *,
        synthetic_location: bool,
    ) -> RouteEstimate: ...


class OSRMRouter:
    """OSRM adapter guarded so external routing only receives demo coordinates."""

    def __init__(self, base_url: str, timeout_seconds: float = 4.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        *,
        synthetic_location: bool,
    ) -> RouteEstimate:
        if not synthetic_location:
            raise PermissionError("external routing is restricted to synthetic locations")
        lon1, lat1 = origin
        lon2, lat2 = destination
        response = httpx.get(
            f"{self.base_url}/route/v1/driving/{lon1},{lat1};{lon2},{lat2}",
            params={"overview": "false"},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        route = response.json()["routes"][0]
        return RouteEstimate(route["distance"], route["duration"], "OSRM", True)


class MockRouter:
    """Deterministic route adapter used by tests and offline demo runs."""

    def __init__(
        self, distance_meters: float = 1200, duration_seconds: float = 420, fail: bool = False
    ) -> None:
        self.distance_meters = distance_meters
        self.duration_seconds = duration_seconds
        self.fail = fail

    def route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        *,
        synthetic_location: bool,
    ) -> RouteEstimate:
        if self.fail:
            raise RuntimeError("simulated routing failure")
        if not synthetic_location:
            raise PermissionError("mock routing accepts demonstration locations only")
        return RouteEstimate(self.distance_meters, self.duration_seconds, "mock", True)


@dataclass(frozen=True)
class FacilityMatch:
    facility: Facility
    straight_line_meters: float
    route: RouteEstimate | None
    reasons: tuple[str, ...]
    limitations: tuple[str, ...]


def _distance_meters(origin: tuple[float, float], facility: Facility) -> float:
    lon, lat = origin
    radius = 6_371_000
    phi1, phi2 = math.radians(lat), math.radians(facility.latitude)
    dphi = phi2 - phi1
    dlambda = math.radians(facility.longitude - lon)
    value = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(value), math.sqrt(1 - value))


def match_facilities(
    database: Session,
    *,
    origin: tuple[float, float],
    required_capabilities: set[str],
    consented: bool,
    synthetic_location: bool,
    requirements_authorized: bool = False,
    router: RoutingProvider | None = None,
    radius_meters: int = 25_000,
) -> list[FacilityMatch]:
    """Rank nearby facilities and disclose unknowns, source age and simulation."""
    if not consented:
        raise PermissionError("explicit demonstration-location consent is required")
    if not requirements_authorized:
        raise PermissionError("care requirements must be clinician-confirmed or a labeled scenario")
    if not -180 <= origin[0] <= 180 or not -90 <= origin[1] <= 90:
        raise ValueError("origin must be longitude, latitude in WGS84")
    if database.get_bind().dialect.name == "postgresql":
        rows = database.execute(
            text("""SELECT id FROM facilities
          WHERE ST_DWithin(ST_SetSRID(ST_MakePoint(longitude, latitude),4326)::geography,
          ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography,:radius)
          AND (external_id NOT LIKE 'grid3-v3:%' OR NOT EXISTS
          (SELECT 1 FROM facilities AS latest WHERE latest.external_id LIKE 'grid3-v4:%'))"""),
            {"lon": origin[0], "lat": origin[1], "radius": radius_meters},
        )
        ids = [row.id for row in rows]
        facilities = (
            list(database.scalars(select(Facility).where(Facility.id.in_(ids)))) if ids else []
        )
    else:
        facilities = list(database.scalars(select(Facility)))
    has_grid3_v4 = any(item.external_id.startswith("grid3-v4:") for item in facilities)
    matches: list[FacilityMatch] = []
    for facility in facilities:
        if has_grid3_v4 and facility.external_id.startswith("grid3-v3:"):
            continue
        distance = _distance_meters(origin, facility)
        if distance > radius_meters or facility.availability is FacilityAvailability.UNAVAILABLE:
            continue
        known_no = any(
            facility.capabilities.get(item) == "not_reported" for item in required_capabilities
        )
        if known_no:
            continue
        reasons = ["within configured search radius"]
        limitations: list[str] = []
        for item in sorted(required_capabilities):
            if facility.capabilities.get(item) == "confirmed":
                reasons.append(f"reported capability: {item}")
            else:
                limitations.append(f"capability {item} is unknown")
        if facility.availability is FacilityAvailability.UNKNOWN:
            limitations.append("facility availability is unknown")
        if facility.is_simulated:
            limitations.append("fictional facility and simulated capacity")
        estimate = None
        if router is not None:
            try:
                estimate = router.route(
                    origin,
                    (facility.longitude, facility.latitude),
                    synthetic_location=synthetic_location,
                )
            except Exception:
                limitations.append("route estimate unavailable")
        if facility.last_verified_at is None:
            limitations.append("verification timestamp unavailable")
        matches.append(
            FacilityMatch(facility, distance, estimate, tuple(reasons), tuple(limitations))
        )
    return sorted(
        matches,
        key=lambda item: (
            item.route.duration_seconds if item.route else item.straight_line_meters,
            item.straight_line_meters,
        ),
    )
