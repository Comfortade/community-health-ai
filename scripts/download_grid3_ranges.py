"""Resumably fetch the licensed GRID3 v3.0 GeoPackage from official HDX."""

from __future__ import annotations

import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / ".tools/datasets/GRID3_NGA_health_facilities_v3_0.gpkg"
PART_DIRECTORY = DESTINATION.parent / ".grid3-parts"
RESOURCE_URL = (
    "https://data.humdata.org/dataset/a1e3e4bc-3699-4fe1-bd17-b38f4e7108d2/"
    "resource/f45c9266-0458-4160-a902-32661a6a67ed/download/"
    "grid3_nga_health_facilities_v3_0.gpkg"
)
EXPECTED_SIZE = 33_513_472
PARALLEL_RANGES = 8


def _download_range(start: int, end: int) -> Path:
    part = PART_DIRECTORY / f"{start:012d}-{end:012d}.part"
    expected = end - start + 1
    if part.exists() and part.stat().st_size == expected:
        return part
    subprocess.run(
        [
            "curl",
            "--fail",
            "--location",
            "--silent",
            "--show-error",
            "--range",
            f"{start}-{end}",
            "--output",
            str(part),
            RESOURCE_URL,
        ],
        check=True,
        timeout=600,
    )
    if part.stat().st_size != expected:
        raise RuntimeError(f"GRID3 range {start}-{end} had an unexpected byte count")
    return part


def main() -> None:
    DESTINATION.parent.mkdir(parents=True, exist_ok=True)
    PART_DIRECTORY.mkdir(parents=True, exist_ok=True)
    current_size = DESTINATION.stat().st_size if DESTINATION.exists() else 0
    if current_size > EXPECTED_SIZE:
        raise RuntimeError("local GRID3 file is larger than the official resource")
    if current_size == EXPECTED_SIZE:
        print(f"GRID3 v3.0 download already complete: {DESTINATION}")
        return

    remaining = EXPECTED_SIZE - current_size
    width = (remaining + PARALLEL_RANGES - 1) // PARALLEL_RANGES
    ranges = [
        (start, min(start + width - 1, EXPECTED_SIZE - 1))
        for start in range(current_size, EXPECTED_SIZE, width)
    ]
    print(
        f"Resuming official GRID3 v3.0 at byte {current_size:,} of "
        f"{EXPECTED_SIZE:,} using {len(ranges)} ranges."
    )
    with ThreadPoolExecutor(max_workers=PARALLEL_RANGES) as executor:
        parts = list(executor.map(lambda bounds: _download_range(*bounds), ranges))

    with DESTINATION.open("ab") as output:
        for part in parts:
            with part.open("rb") as source:
                while block := source.read(1024 * 1024):
                    output.write(block)
    if DESTINATION.stat().st_size != EXPECTED_SIZE:
        raise RuntimeError("assembled GRID3 file does not match official resource size")
    for part in parts:
        part.unlink(missing_ok=True)
    PART_DIRECTORY.rmdir()
    print(f"GRID3 v3.0 download completed: {DESTINATION}")


if __name__ == "__main__":
    main()
