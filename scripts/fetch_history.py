#!/usr/bin/env python3
"""Fetch the raw annual data behind long-term strength in the historical scenarios.

Stores raw values with their sources in `data/history/`; `scripts/apply_history.mjs`
converts them to score changes. Dimensions without a suitable open series are left out
and never estimated. Any failed or incomplete download stops the script before anything
is written.

Usage:
  python3 scripts/fetch_history.py && npm run history:apply && npm run build:web
"""

from __future__ import annotations

import csv
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fetch_benchmark import OWID_URL, POINTS_PER_LOG, download

OUT_DIR = Path("data/history")
OWID_DATASETS = "https://raw.githubusercontent.com/owid/owid-datasets/master/datasets/"
WB_PATENTS = "https://api.worldbank.org/v2/country/USA;JPN/indicator/IP.PAT.RESD?format=json&per_page=200&date=1980:1995"
COW = "Correlates of War! National Material Capabilities (v4.0)"
COW_MILEX = "Military expenditure (1914-2007, current prices) (Correlates of War: National Material Capabilities (v4.0))"
MADDISON = "Maddison Project Database 2020 (Bolt and van Zanden (2020))"
SIPRI = "SIPRI Military Expenditure Database"

Rows = list[dict[str, str]]


def dataset_url(name: str) -> str:
    return f"{OWID_DATASETS}{quote(name)}/{quote(name)}.csv"


def read_rows(body: str) -> Rows:
    return list(csv.DictReader(io.StringIO(body.lstrip("\ufeff"))))


def column(rows: Rows, entity: str, name: str) -> dict[int, float]:
    """One series; blank, zero and -9 (the COW code for missing) are not values."""
    out: dict[int, float] = {}
    for row in rows:
        if (row.get("Entity") or row.get("country")) == entity and row[name]:
            value = float(row[name])
            if value > 0:
                out[int(row.get("Year") or row["year"])] = value
    return out


def indicator(a: dict[int, float], b: dict[int, float], first: int, last: int, **meta: str) -> dict[str, Any]:
    """Keep the years between `first` and `last` that both sides report."""
    years = [y for y in range(first, last + 1) if y in a and y in b]
    if not years or years[0] != first or years[-1] != last:
        raise ValueError(f"{meta['id']}: expected data from {first} to {last}, got {years[:1]}..{years[-1:]}")
    return {**meta, "valuesA": {str(y): a[y] for y in years}, "valuesB": {str(y): b[y] for y in years}}


def build() -> dict[str, dict[str, Any]]:
    maddison = read_rows(download(dataset_url(MADDISON)))
    cow = read_rows(download(dataset_url(COW)))
    sipri = read_rows(download(dataset_url(SIPRI)))
    energy = read_rows(download(OWID_URL))
    patents: dict[str, dict[int, float]] = {"USA": {}, "JPN": {}}
    for row in json.loads(download(WB_PATENTS))[1]:
        if row["value"]:
            patents[row["countryiso3code"]][int(row["date"])] = float(row["value"])

    def gdp(entity: str) -> dict[int, float]:
        return column(maddison, entity, "GDP")

    def energy_use(entity: str) -> dict[int, float]:
        return column(energy, entity, "primary_energy_consumption")

    owid = "https://github.com/owid/owid-datasets"
    gdp_meta = dict(id="gdp", dim="D2", label="實質 GDP", unit="2011 international $",
                    source="Maddison Project Database 2020 (Bolt & van Zanden), via Our World in Data", sourceUrl=owid)
    energy_meta = dict(id="energy_use", dim="D3", label="初級能源消費", unit="TWh",
                       source="Our World in Data energy dataset", sourceUrl="https://github.com/owid/energy-data")
    stamp = {"retrievedAt": datetime.now(timezone.utc).date().isoformat(), "pointsPerLog": POINTS_PER_LOG}
    return {
        "cold_war_1947_1991": {
            "scenarioId": "cold_war_1947_1991", **stamp,
            "indicators": [
                indicator(gdp("United States"), gdp("Former USSR"), 1947, 1991, **gdp_meta),
                indicator(energy_use("United States"), energy_use("USSR"), 1965, 1991, **energy_meta),
                # The USSR series drops from 318 to 119 billion US$ in 1989, which looks like a
                # change of estimation method rather than a real cut, so it ends in 1988.
                indicator(column(cow, "United States", COW_MILEX), column(cow, "Russia", COW_MILEX), 1947, 1988,
                          id="military_spending", dim="D4", label="軍費（蘇聯為估計值）", unit="thousand current US$",
                          source="Correlates of War NMC v4.0, via Our World in Data", sourceUrl=owid),
            ],
        },
        "us_jp_1980_1995": {
            "scenarioId": "us_jp_1980_1995", **stamp,
            "indicators": [
                indicator(patents["USA"], patents["JPN"], 1980, 1995, id="patents", dim="D1", label="本國居民專利申請數",
                          unit="applications", source="World Bank WDI IP.PAT.RESD (WIPO)",
                          sourceUrl="https://data.worldbank.org/indicator/IP.PAT.RESD"),
                indicator(gdp("United States"), gdp("Japan"), 1980, 1995, **gdp_meta),
                indicator(energy_use("United States"), energy_use("Japan"), 1980, 1995, **energy_meta),
                indicator(column(sipri, "United States", "military_expenditure"),
                          column(sipri, "Japan", "military_expenditure"), 1980, 1995,
                          id="military_spending", dim="D4", label="軍費", unit="constant 2019 US$",
                          source="SIPRI Military Expenditure Database, via Our World in Data", sourceUrl=owid),
            ],
        },
    }


def main() -> int:
    try:
        files = build()
    except (OSError, ValueError, KeyError, IndexError) as exc:
        print(f"[ERROR] History data not updated: {exc}", file=sys.stderr)
        return 1
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = OUT_DIR / f"{name}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for ind in data["indicators"]:
            years = list(ind["valuesA"])
            print(f"{name} {ind['dim']} {ind['id']}: {years[0]}-{years[-1]} ({len(years)} years)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
