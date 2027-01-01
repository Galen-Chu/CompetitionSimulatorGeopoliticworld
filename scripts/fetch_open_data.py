#!/usr/bin/env python3
"""Open-Data Hard-Anchor Fetcher & Normalizer (v1.2 Route A).

Zero third-party dependencies (Python 3.10+ stdlib only).

Modes:
  --offline-demo   Runs deterministically with curated 2024-2025 World Bank WDI /
                   McDowell Space / Energy Institute fixtures (CI-safe, no network).
  --live           Queries public keyless World Bank WDI REST API for USA vs CHN
                   indicators and normalizes them into [0, 100] D1-D6 anchor scores.
  --out <path>     Write structured anchor report JSON to disk.

Example:
  python3 scripts/fetch_open_data.py --offline-demo
  python3 scripts/fetch_open_data.py --live --out /tmp/us_cn_anchors.json
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fetch_open_data_blueprint import normalize_to_anchor_score

# Keyless public World Bank WDI indicators mapped to D1-D6 sub-metrics
WB_INDICATORS: list[dict[str, Any]] = [
    {
        "code": "GB.XPD.RSDV.GD.ZS",
        "dim": "D1",
        "label": "R&D expenditure (% of GDP)",
        "low": 0.5,
        "high": 4.2,
    },
    {
        "code": "NY.GDP.MKTP.PP.CD",
        "dim": "D2",
        "label": "GDP, PPP (current international $)",
        "low": 5.0e12,
        "high": 40.0e12,
    },
    {
        "code": "EG.USE.PCAP.KG.OE",
        "dim": "D3",
        "label": "Energy use (kg oil equivalent per capita)",
        "low": 1000.0,
        "high": 8000.0,
    },
    {
        "code": "MS.MIL.XPND.CD",
        "dim": "D4",
        "label": "Military expenditure (current USD)",
        "low": 50.0e9,
        "high": 1050.0e9,
    },
    {
        "code": "SP.DYN.LE00.IN",
        "dim": "D6",
        "label": "Life expectancy at birth (years)",
        "low": 65.0,
        "high": 85.0,
    },
]

# Deterministic offline fixture reflecting curated 2024 public institutional releases
OFFLINE_FIXTURE: dict[str, dict[str, dict[str, Any]]] = {
    "USA": {
        "GB.XPD.RSDV.GD.ZS": {"year": "2023", "value": 3.59, "source": "World Bank WDI (fixture)"},
        "NY.GDP.MKTP.PP.CD": {"year": "2024", "value": 29.18e12, "source": "World Bank WDI (fixture)"},
        "EG.USE.PCAP.KG.OE": {"year": "2023", "value": 6450.0, "source": "Energy Institute / WDI (fixture)"},
        "MS.MIL.XPND.CD": {"year": "2024", "value": 916.0e9, "source": "SIPRI / WDI (fixture)"},
        "SP.DYN.LE00.IN": {"year": "2023", "value": 78.4, "source": "World Bank WDI (fixture)"},
    },
    "CHN": {
        "GB.XPD.RSDV.GD.ZS": {"year": "2023", "value": 2.65, "source": "World Bank WDI (fixture)"},
        "NY.GDP.MKTP.PP.CD": {"year": "2024", "value": 37.07e12, "source": "World Bank WDI (fixture)"},
        "EG.USE.PCAP.KG.OE": {"year": "2023", "value": 3180.0, "source": "Energy Institute / WDI (fixture)"},
        "MS.MIL.XPND.CD": {"year": "2024", "value": 296.0e9, "source": "SIPRI / WDI (fixture)"},
        "SP.DYN.LE00.IN": {"year": "2023", "value": 78.6, "source": "World Bank WDI (fixture)"},
    },
}


def fetch_wb_latest(country_iso3: str, indicator_code: str, timeout: float = 12.0) -> dict[str, Any] | None:
    url = (
        f"https://api.worldbank.org/v2/country/{country_iso3}/indicator/{indicator_code}"
        "?format=json&per_page=10&mrv=5"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "CompetitionSimulatorGeopoliticworld/1.3"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        return None
    for row in payload[1]:
        if row.get("value") is not None:
            return {
                "year": str(row.get("date")),
                "value": float(row["value"]),
                "source": f"World Bank WDI live ({indicator_code})",
            }
    return None


def build_anchor_report(live: bool, countries: tuple[str, str] = ("USA", "CHN")) -> dict[str, Any]:
    raw_observations: dict[str, list[dict[str, Any]]] = {c: [] for c in countries}
    normalized_scores: dict[str, dict[str, float]] = {c: {} for c in countries}
    live_count = 0
    fixture_count = 0

    for iso in countries:
        for ind in WB_INDICATORS:
            obs: dict[str, Any] | None = None
            if live:
                try:
                    obs = fetch_wb_latest(iso, ind["code"])
                except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                    print(f"[WARN] Live fetch failed for {iso}/{ind['code']}: {exc}; falling back to fixture", file=sys.stderr)
                else:
                    if obs is None:
                        print(f"[WARN] No live data for {iso}/{ind['code']}; falling back to fixture", file=sys.stderr)
            if obs is not None:
                live_count += 1
            else:
                obs = OFFLINE_FIXTURE.get(iso, {}).get(ind["code"])
                if obs is None:
                    continue
                fixture_count += 1

            score = normalize_to_anchor_score(obs["value"], ind["low"], ind["high"])
            normalized_scores[iso][ind["dim"]] = score
            raw_observations[iso].append(
                {
                    "dim": ind["dim"],
                    "indicator": ind["code"],
                    "label": ind["label"],
                    "year": obs["year"],
                    "rawValue": obs["value"],
                    "normalizedScore": score,
                    "source": obs["source"],
                }
            )

    # Label by where the values actually came from, not by the mode requested.
    if live_count == 0:
        mode = "offline-fixture"
    elif fixture_count == 0:
        mode = "live"
    else:
        mode = "partial-live"

    return {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "liveObservationCount": live_count,
        "fixtureObservationCount": fixture_count,
        "actors": list(countries),
        "normalizedDimensionAnchors": normalized_scores,
        "observations": raw_observations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch and normalize public hard-data anchors")
    parser.add_argument("--live", action="store_true", help="Fetch live World Bank WDI data via HTTPS")
    parser.add_argument("--offline-demo", action="store_true", help="Run deterministic offline fixture demo")
    parser.add_argument("--out", type=Path, default=None, help="Optional path to write JSON report")
    parser.add_argument("--json", action="store_true", help="Print raw JSON to stdout")
    args = parser.parse_args()

    live = bool(args.live and not args.offline_demo)
    report = build_anchor_report(live=live)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"=== Open-Data Anchor Report ({report['mode']}) ===")
    print(f"Observations: {report['liveObservationCount']} live, {report['fixtureObservationCount']} fixture")
    for iso in report["actors"]:
        print(f"\nActor: {iso}")
        print(f"  {'Dim':<5} {'Year':<6} {'Score':>7}  {'Indicator':<22} {'Raw Value':>16}")
        print("  " + "-" * 62)
        for obs in report["observations"][iso]:
            print(
                f"  {obs['dim']:<5} {obs['year']:<6} {obs['normalizedScore']:>7.2f}  "
                f"{obs['indicator']:<22} {obs['rawValue']:>16.4g}"
            )
    if args.out is not None:
        print(f"\nSaved report to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
