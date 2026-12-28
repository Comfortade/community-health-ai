"""Synthetic-safe facility import, spatial search and route abstraction."""

import csv
import math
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
                    record = Facility(external_id=external_id, name=value("name"),
                                      facility_type=value("facility_type"), latitude=lat,
                                      longitude=lon, address=value("address"),
                                      data_source=mapping.data_source, is_simulated=False)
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


@dataclass(frozen=True)
class RouteEstimate:
    distance_meters: float
    duration_seconds: float
    source: str
    simulated: bool


class RoutingProvider(Protocol):
    def route(self, origin: tuple[float, float], destination: tuple[float, float], *,
              synthetic_location: bool) -> RouteEstimate: ...


class OSRMRouter:
    """OSRM adapter guarded so external routing only receives demo coordinates."""

    def __init__(self, base_url: str, timeout_seconds: float = 4.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def route(self, origin: tuple[float, float], destination: tuple[float, float], *,
              synthetic_location: bool) -> RouteEstimate:
        if not synthetic_location:
            raise PermissionError("external routing is restricted to synthetic locations")
        lon1, lat1 = origin
        lon2, lat2 = destination
        response = httpx.get(
            f"{self.base_url}/route/v1/driving/{lon1},{lat1};{lon2},{lat2}",
            params={"overview": "false"}, timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        route = response.json()["routes"][0]
        return RouteEstimate(route["distance"], route["duration"], "OSRM", True)


class MockRouter:
    """Deterministic route adapter used by tests and offline demo runs."""

    def __init__(self, distance_meters: float = 1200, duration_seconds: float = 420,
                 fail: bool = False) -> None:
        self.distance_meters = distance_meters
        self.duration_seconds = duration_seconds
        self.fail = fail

    def route(self, origin: tuple[float, float], destination: tuple[float, float], *,
              synthetic_location: bool) -> RouteEstimate:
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
    if not synthetic_location:
        raise PermissionError("only explicitly synthetic locations are routable in this stage")
    if not requirements_authorized:
        raise PermissionError("care requirements must be clinician-confirmed or a labeled scenario")
    if not -180 <= origin[0] <= 180 or not -90 <= origin[1] <= 90:
        raise ValueError("origin must be longitude, latitude in WGS84")
    if database.get_bind().dialect.name == "postgresql":
        rows = database.execute(text("""SELECT id FROM facilities
          WHERE ST_DWithin(ST_SetSRID(ST_MakePoint(longitude, latitude),4326)::geography,
          ST_SetSRID(ST_MakePoint(:lon,:lat),4326)::geography,:radius)"""),
          {"lon": origin[0], "lat": origin[1], "radius": radius_meters})
        ids = [row.id for row in rows]
        facilities = (
            list(database.scalars(select(Facility).where(Facility.id.in_(ids)))) if ids else []
        )
    else:
        facilities = list(database.scalars(select(Facility)))
    matches: list[FacilityMatch] = []
    for facility in facilities:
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
                estimate = router.route(origin, (facility.longitude, facility.latitude),
                                        synthetic_location=synthetic_location)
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
