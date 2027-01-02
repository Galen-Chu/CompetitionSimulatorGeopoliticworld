#!/usr/bin/env python3
"""Fetch the raw annual data behind the US-China benchmark.

Stores raw values with their sources; converting them to score changes happens in
`packages/core/src/benchmark.ts`. There is no fallback data: any failed or incomplete
download stops the script and leaves the existing file alone.

The indicators were fixed before looking at how well the model scores. D5 (alliances) has
no suitable open series and life expectancy is too weak a measure of D6, so neither is used.

Usage:
  python3 scripts/fetch_benchmark.py [--out data/benchmarks/us_cn_2022_2026.json]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE_YEAR = 2022
TREND_YEARS = (2017, 2022)  # the trend must not use data after the base year
POINTS_PER_LOG = 10
SIDES = {"USA": "valuesA", "CHN": "valuesB"}
USER_AGENT = "CompetitionSimulatorGeopoliticworld/2.1"
WB_URL = "https://api.worldbank.org/v2/country/USA;CHN/indicator/{code}?format=json&per_page=200&date={start}:{end}"
OWID_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"

Series = dict[str, dict[str, float]]


def download(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def parse_world_bank(body: str) -> Series:
    payload = json.loads(body)
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise ValueError(f"unexpected World Bank response: {body[:200]}")
    out: Series = {iso: {} for iso in SIDES}
    for row in payload[1]:
        if row["value"] is not None and row["countryiso3code"] in out:
            out[row["countryiso3code"]][row["date"]] = float(row["value"])
    return out


def parse_owid(body: str, column: str) -> Series:
    out: Series = {iso: {} for iso in SIDES}
    for row in csv.DictReader(io.StringIO(body)):
        if row["iso_code"] in out and int(row["year"]) >= TREND_YEARS[0] and row[column]:
            out[row["iso_code"]][row["year"]] = float(row[column])
    return out


def rd_spending(share_of_gdp: Series, gdp: Series) -> Series:
    return {
        iso: {y: round(pct / 100 * gdp[iso][y], 0) for y, pct in share_of_gdp[iso].items() if y in gdp[iso]}
        for iso in SIDES
    }


def make_indicator(series: Series, **meta: str) -> dict[str, Any]:
    """Keep only years that both sides report, so every stored value can be compared."""
    years = sorted(set(series["USA"]) & set(series["CHN"]))
    needed = [str(y) for y in range(TREND_YEARS[0], BASE_YEAR + 2)]
    missing = [y for y in needed if y not in years]
    if missing:
        raise ValueError(f"{meta['id']}: both countries need a value for {', '.join(missing)}")
    return {**meta, **{key: {y: series[iso][y] for y in years} for iso, key in SIDES.items()}}


def build_benchmark() -> dict[str, Any]:
    end = datetime.now(timezone.utc).year

    def world_bank(code: str) -> Series:
        return parse_world_bank(download(WB_URL.format(code=code, start=TREND_YEARS[0], end=end)))

    gdp = world_bank("NY.GDP.MKTP.PP.KD")
    rd = rd_spending(world_bank("GB.XPD.RSDV.GD.ZS"), gdp)
    military = world_bank("MS.MIL.XPND.CD")
    electricity = parse_owid(download(OWID_URL), "electricity_generation")
    wb = "https://data.worldbank.org/indicator/"
    return {
        "scenarioId": "us_cn_2022_2026",
        "retrievedAt": datetime.now(timezone.utc).date().isoformat(),
        "baseYear": BASE_YEAR,
        "trendYears": list(TREND_YEARS),
        "pointsPerLog": POINTS_PER_LOG,
        "indicators": [
            make_indicator(rd, id="rd_spending", dim="D1", label="研發支出總額", unit="constant 2021 international $",
                           source="World Bank WDI GB.XPD.RSDV.GD.ZS × NY.GDP.MKTP.PP.KD", sourceUrl=wb + "GB.XPD.RSDV.GD.ZS"),
            make_indicator(gdp, id="gdp_ppp", dim="D2", label="實質 GDP（購買力平價）", unit="constant 2021 international $",
                           source="World Bank WDI NY.GDP.MKTP.PP.KD", sourceUrl=wb + "NY.GDP.MKTP.PP.KD"),
            make_indicator(electricity, id="electricity", dim="D3", label="發電量", unit="TWh",
                           source="Our World in Data energy dataset", sourceUrl="https://github.com/owid/energy-data"),
            make_indicator(military, id="military_spending", dim="D4", label="軍費", unit="current US$",
                           source="World Bank WDI MS.MIL.XPND.CD (SIPRI)", sourceUrl=wb + "MS.MIL.XPND.CD"),
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch raw US-China benchmark data")
    parser.add_argument("--out", type=Path, default=Path("data/benchmarks/us_cn_2022_2026.json"))
    args = parser.parse_args()
    try:
        benchmark = build_benchmark()
    except (OSError, ValueError, KeyError) as exc:
        print(f"[ERROR] Benchmark not updated: {exc}", file=sys.stderr)
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(benchmark, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for ind in benchmark["indicators"]:
        print(f"{ind['dim']} {ind['id']}: {', '.join(ind['valuesA'])}")
    print(f"Saved {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
