#!/usr/bin/env python3
"""Open-Data Ingestion Blueprint for Bipolar Geopolitics Anchor Calibration.

Maps public, reproducible academic & institutional open datasets to the v1.0
Six-Dimension (D1-D6) hard-data anchors and Dual-Axis Proxy Alignment scores.

This module provides:
1. A structured registry of open-data feeds (modern US-China + historical Cold War).
2. A deterministic normalizer (`normalize_to_anchor_score`) converting raw hard
   indicators into comparable [0, 100] dimension anchor scores.
3. A CLI (`--list-sources`) to inspect configured feeds and target dimensions.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class OpenDataSource:
    id: str
    name: str
    era: str  # "modern" | "cold_war" | "both"
    dimensions: tuple[str, ...]
    cadence: str
    url: str
    metrics: str


OPEN_DATA_REGISTRY: tuple[OpenDataSource, ...] = (
    OpenDataSource(
        id="gdelt_v2",
        name="GDELT 2.0 Global Events & Tone",
        era="modern",
        dimensions=("D4", "D5", "D6"),
        cadence="15min / daily",
        url="https://www.gdeltproject.org/",
        metrics="Event volume, Goldstein conflict/cooperation scale, media tone",
    ),
    OpenDataSource(
        id="unga_voeten",
        name="UN General Assembly Ideal Point Voting (Voeten / Harvard Dataverse)",
        era="both",
        dimensions=("D5",),
        cadence="annual",
        url="https://dataverse.harvard.edu/dataverse/Voeten",
        metrics="Country-year diplomatic alignment distance to Side A vs Side B (A_sec proxy)",
    ),
    OpenDataSource(
        id="sipri_milex",
        name="SIPRI Military Expenditure & Arms Transfers Database",
        era="both",
        dimensions=("D4", "D5"),
        cadence="annual",
        url="https://www.sipri.org/databases",
        metrics="Real military spending, TIV arms-transfer dependency shares",
    ),
    OpenDataSource(
        id="mcdowell_space",
        name="Jonathan McDowell General Catalog of Artificial Space Objects (GCAT)",
        era="both",
        dimensions=("D1", "D4"),
        cadence="monthly",
        url="https://planet4589.org/space/gcat/",
        metrics="Annual orbital launch mass, active LEO/GEO/MEO military & comms satellites",
    ),
    OpenDataSource(
        id="maddison_gdp",
        name="Maddison Project Database (Historical GDP & Industrial Output)",
        era="cold_war",
        dimensions=("D2",),
        cadence="historical annual",
        url="https://www.rug.nl/ggdc/historicaldevelopment/maddison/",
        metrics="Comparable historical PPP GDP and per-capita productivity trajectories",
    ),
    OpenDataSource(
        id="energy_institute",
        name="Energy Institute Statistical Review of World Energy",
        era="both",
        dimensions=("D3",),
        cadence="annual",
        url="https://www.energyinst.org/statistical-review",
        metrics="Primary energy output, electricity generation, nuclear/renewables & oil/gas reserves",
    ),
    OpenDataSource(
        id="world_bank_unctad",
        name="World Bank WDI & UNCTAD Maritime / Trade Flows",
        era="modern",
        dimensions=("D2", "D5", "D6"),
        cadence="quarterly / annual",
        url="https://data.worldbank.org/",
        metrics="Bilateral trade dependency (A_eco), shipbuilding tonnage, life expectancy & R&D % GDP",
    ),
)


def normalize_to_anchor_score(
    value: float,
    low_ref: float,
    high_ref: float,
    invert: bool = False,
) -> float:
    """Linearly map a hard-data metric into a [0, 100] dimension anchor score."""
    if high_ref <= low_ref:
        raise ValueError("high_ref must be strictly greater than low_ref")
    ratio = (value - low_ref) / (high_ref - low_ref)
    if invert:
        ratio = 1.0 - ratio
    return round(max(0.0, min(100.0, ratio * 100.0)), 2)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect open-data anchor sources")
    parser.add_argument("--era", choices=("all", "modern", "cold_war"), default="all")
    parser.add_argument("--json", action="store_true", help="Print registry as JSON")
    args = parser.parse_args()

    selected = [
        src
        for src in OPEN_DATA_REGISTRY
        if args.era == "all" or src.era in (args.era, "both")
    ]

    if args.json:
        print(json.dumps([asdict(s) for s in selected], ensure_ascii=False, indent=2))
        return 0

    print(f"Configured Open-Data Anchor Feeds ({len(selected)}):")
    for s in selected:
        dims = ",".join(s.dimensions)
        print(f"- [{s.id}] {s.name} ({s.era} | {dims} | {s.cadence})")
        print(f"    URL    : {s.url}")
        print(f"    Metrics: {s.metrics}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
