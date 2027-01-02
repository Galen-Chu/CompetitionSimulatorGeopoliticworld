#!/usr/bin/env python3
"""Validate all JSON scenario files under scenarios/ against v1.0 domain invariants.

Zero third-party dependencies (Python 3.10+ stdlib only). Checks:
- Required top-level fields and actor color hex format
- Base dimension scores D1-D6 in [0, 100]
- Proxy alignment axes in [-100, 100] and leverage bounds
- Event dates (YYYY-MM-DD) in non-decreasing chronological order
- Valid level (L1-L4), regime, magnitude [0.6, 1.5], credibility [0.2, 1.0]
- Cross-dimension gamma weights summing to 1.0 (within 1e-6)
- Referential integrity of origin, arcs, proxyShifts, and defaultCountry
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DIMS = ("D1", "D2", "D3", "D4", "D5", "D6")
LEVELS = {"L1", "L2", "L3", "L4"}
REGIMES = {"zero_sum", "lose_lose", "win_win", "unilateral"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def validate_scenario(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"JSON parse error: {exc}"]

    for key in (
        "id",
        "schemaVersion",
        "name",
        "sideA",
        "sideB",
        "defaultCountry",
        "baseScores",
        "proxies",
        "events",
    ):
        if key not in data:
            errors.append(f"Missing required top-level field '{key}'")
    if errors:
        return errors

    for side_key in ("sideA", "sideB"):
        side = data[side_key]
        if not HEX_RE.match(str(side.get("color", ""))):
            errors.append(f"{side_key}.color must be #RRGGBB, got {side.get('color')!r}")

    for side_code in ("A", "B"):
        scores = data["baseScores"].get(side_code, {})
        for d in DIMS:
            v = scores.get(d)
            if not isinstance(v, (int, float)) or not (0 <= v <= 100):
                errors.append(f"baseScores.{side_code}.{d} must be in [0, 100], got {v!r}")

    trend = data.get("trend")
    if trend is not None:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(trend.get("startDate", ""))):
            errors.append(f"trend.startDate must be YYYY-MM-DD, got {trend.get('startDate')!r}")
        for d, v in trend.get("gapPerYear", {}).items():
            if d not in DIMS or not isinstance(v, (int, float)) or not (-5 <= v <= 5):
                errors.append(f"trend.gapPerYear.{d} must be a D1-D6 number in [-5, 5], got {v!r}")

    history = data.get("history")
    if history is not None:
        if trend is not None:
            errors.append("use either trend or history, not both")
        for d, years in history.get("gapChange", {}).items():
            if d not in DIMS or not isinstance(years, dict) or not years:
                errors.append(f"history.gapChange.{d} must be a D1-D6 entry with at least one year")
                continue
            for y, v in years.items():
                if not re.fullmatch(r"\d{4}", y) or not isinstance(v, (int, float)) or not (-100 <= v <= 100):
                    errors.append(f"history.gapChange.{d}.{y} must be a year with a number in [-100, 100], got {v!r}")

    proxies = data["proxies"]
    if not isinstance(proxies, dict) or len(proxies) < 2:
        errors.append("proxies must define at least 2 entries (core actors)")
        return errors

    if data["defaultCountry"] not in proxies:
        errors.append(f"defaultCountry {data['defaultCountry']!r} not found in proxies")

    for iso, p in proxies.items():
        for axis in ("a_sec", "a_eco"):
            val = p.get(axis)
            if not isinstance(val, (int, float)) or not (-100 <= val <= 100):
                errors.append(f"proxies.{iso}.{axis} out of [-100, 100]: {val!r}")
        lev = p.get("lev", {})
        for d in DIMS:
            lv = lev.get(d)
            if not isinstance(lv, (int, float)) or not (0 <= lv <= 0.2):
                errors.append(f"proxies.{iso}.lev.{d} out of [0, 0.2]: {lv!r}")

    events = data["events"]
    if not isinstance(events, list) or len(events) == 0:
        errors.append("events must be a non-empty list")
        return errors

    seen_ids: set[str] = set()
    prev_date = ""
    for idx, ev in enumerate(events):
        eid = ev.get("id", f"index:{idx}")
        if eid in seen_ids:
            errors.append(f"Duplicate event id {eid!r}")
        seen_ids.add(eid)

        date = str(ev.get("date", ""))
        if not DATE_RE.match(date):
            errors.append(f"Event {eid}: invalid date {date!r}")
        elif prev_date and date < prev_date:
            errors.append(f"Event {eid}: date {date} is earlier than previous event {prev_date}")
        prev_date = date

        if ev.get("level") not in LEVELS:
            errors.append(f"Event {eid}: invalid level {ev.get('level')!r}")
        if ev.get("regime") not in REGIMES:
            errors.append(f"Event {eid}: invalid regime {ev.get('regime')!r}")

        mag = ev.get("mag")
        if not isinstance(mag, (int, float)) or not (0.6 <= mag <= 1.5):
            errors.append(f"Event {eid}: mag must be in [0.6, 1.5], got {mag!r}")

        cred = ev.get("cred")
        if not isinstance(cred, (int, float)) or not (0.2 <= cred <= 1.0):
            errors.append(f"Event {eid}: cred must be in [0.2, 1.0], got {cred!r}")

        origin = ev.get("origin")
        if origin not in proxies:
            errors.append(f"Event {eid}: origin {origin!r} not in proxies")

        for arc_iso in ev.get("arcs", []):
            if arc_iso not in proxies:
                errors.append(f"Event {eid}: arc target {arc_iso!r} not in proxies")

        impacts = ev.get("impacts", [])
        if not impacts:
            errors.append(f"Event {eid}: impacts must be non-empty")
        else:
            gamma_sum = 0.0
            for imp in impacts:
                if imp.get("dim") not in DIMS:
                    errors.append(f"Event {eid}: invalid impact dim {imp.get('dim')!r}")
                g = imp.get("gamma", 0)
                if not isinstance(g, (int, float)) or g <= 0 or g > 1:
                    errors.append(f"Event {eid}: impact gamma out of (0, 1]: {g!r}")
                gamma_sum += float(g)
                for dk in ("dirA", "dirB"):
                    if imp.get(dk) not in (-1, 0, 1):
                        errors.append(f"Event {eid}: {dk} must be -1, 0, or 1")
                for sk in ("sigA", "sigB"):
                    sv = imp.get(sk)
                    if not isinstance(sv, (int, float)) or not (0 <= sv <= 1):
                        errors.append(f"Event {eid}: {sk} must be in [0, 1]")
            if abs(gamma_sum - 1.0) > 1e-6:
                errors.append(f"Event {eid}: impact gammas sum to {gamma_sum:.4f}, expected 1.0")

        for ps in ev.get("proxyShifts", []):
            if ps.get("iso") not in proxies:
                errors.append(f"Event {eid}: proxyShift iso {ps.get('iso')!r} not in proxies")

    for a_idx, anchor in enumerate(data.get("groundTruthAnchors", [])):
        aid = anchor.get("eventId")
        if aid not in seen_ids:
            errors.append(f"groundTruthAnchors[{a_idx}]: unknown eventId {aid!r}")
        if anchor.get("side") not in ("A", "B"):
            errors.append(f"groundTruthAnchors[{a_idx}]: invalid side {anchor.get('side')!r}")
        if anchor.get("dim") not in DIMS:
            errors.append(f"groundTruthAnchors[{a_idx}]: invalid dim {anchor.get('dim')!r}")
        obs = anchor.get("observedScore")
        if not isinstance(obs, (int, float)) or not (0 <= obs <= 100):
            errors.append(f"groundTruthAnchors[{a_idx}]: observedScore out of [0, 100]: {obs!r}")

    for l_idx, link in enumerate(data.get("networkLinks", [])):
        if link.get("from") not in proxies or link.get("to") not in proxies:
            errors.append(f"networkLinks[{l_idx}]: unknown proxy ISO {link.get('from')!r}->{link.get('to')!r}")
        w = link.get("weight", 0)
        if not isinstance(w, (int, float)) or not (0 < w <= 0.6):
            errors.append(f"networkLinks[{l_idx}]: weight out of (0, 0.6]: {w!r}")

    for b_idx, bloc in enumerate(data.get("regionalBlocs", [])):
        for m in bloc.get("members", []):
            if m not in proxies:
                errors.append(f"regionalBlocs[{b_idx}]: unknown member ISO {m!r}")

    for br_idx, br in enumerate(data.get("branches", [])):
        if br.get("forkFromEventId") not in seen_ids:
            errors.append(f"branches[{br_idx}]: unknown forkFromEventId {br.get('forkFromEventId')!r}")
        prob = br.get("probability", 0)
        if not isinstance(prob, (int, float)) or not (0 < prob <= 1):
            errors.append(f"branches[{br_idx}]: invalid probability {prob!r}")
        for bev in br.get("events", []):
            g_sum = sum(float(imp.get("gamma", 0)) for imp in bev.get("impacts", []))
            if abs(g_sum - 1.0) > 1e-6:
                errors.append(f"branches[{br_idx}].{bev.get('id')}: gamma sum {g_sum:.4f} != 1.0")

    return errors


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    scenarios_dir = repo_root / "scenarios"
    files = sorted(scenarios_dir.glob("*.json"))
    if not files:
        print("No scenario JSON files found in scenarios/", file=sys.stderr)
        return 1

    has_error = False
    for path in files:
        errs = validate_scenario(path)
        if errs:
            has_error = True
            print(f"[FAIL] {path.name}:")
            for e in errs:
                print(f"  - {e}")
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
            print(
                f"[OK]   {path.name} "
                f"(id={data['id']}, proxies={len(data['proxies'])}, events={len(data['events'])})"
            )

    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
