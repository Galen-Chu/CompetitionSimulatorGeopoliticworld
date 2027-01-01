#!/usr/bin/env python3
"""Write reviewed news candidates into the official scenario timeline.

Nothing is written unless every requested event passes all checks. Sample data,
duplicates and events without a decided direction are refused.

Usage:
  npm run news:promote -- --list
  npm run news:promote -- NEWS_CL_1234ABCD [MORE_IDS ...] [--dry-run]
  npm run news:promote -- NEWS_CL_1234ABCD --regime unilateral --dirs D4=0,1 D2=-1,0
"""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from ingest_news import tokenize
from validate_scenarios import DIMS, REGIMES, validate_scenario

REPO_ROOT = Path(__file__).resolve().parent.parent
AUTO_PREFIX = "[自動擷取] "
UNDECIDED = "方向待人工判定"


class PromotionError(Exception):
    """A candidate cannot be promoted as it stands."""


def parse_dirs(specs: list[str]) -> dict[str, tuple[int, int]]:
    """Parse DIM=A,B pairs, e.g. D4=0,1 (no US effect, China gains)."""
    out: dict[str, tuple[int, int]] = {}
    for spec in specs:
        dim, _, pair = spec.partition("=")
        try:
            a, b = (int(x) for x in pair.split(","))
        except ValueError:
            raise PromotionError(f"--dirs {spec!r}: expected DIM=A,B, e.g. D4=0,1") from None
        if dim not in DIMS or a not in (-1, 0, 1) or b not in (-1, 0, 1):
            raise PromotionError(f"--dirs {spec!r}: use D1-D6 and -1, 0 or 1")
        out[dim] = (a, b)
    return out


def is_undecided(event: dict[str, Any]) -> bool:
    return all(imp["dirA"] == 0 and imp["dirB"] == 0 for imp in event["impacts"])


def prepare_event(
    candidate: dict[str, Any],
    dirs: dict[str, tuple[int, int]] | None = None,
    regime: str | None = None,
) -> dict[str, Any]:
    """Turn a reviewed candidate into a scenario event, applying the reviewer's decisions."""
    event = copy.deepcopy(candidate["event"])
    event["title"] = event["title"].removeprefix(AUTO_PREFIX)

    by_dim = {imp["dim"]: imp for imp in event["impacts"]}
    for dim, (a, b) in (dirs or {}).items():
        if dim not in by_dim:
            raise PromotionError(f"{event['id']}: has no {dim} impact (only {', '.join(by_dim)})")
        by_dim[dim]["dirA"], by_dim[dim]["dirB"] = a, b
    if is_undecided(event):
        raise PromotionError(f"{event['id']}: direction is undecided; set it with --dirs, e.g. --dirs {next(iter(by_dim))}=0,1")

    if regime:
        event["regime"] = regime
    event["perspectives"]["n"] = event["perspectives"]["n"].replace(UNDECIDED, event["regime"])

    urls = [u for u in candidate.get("articleUrls", []) if u.startswith("https://")]
    if urls:
        event["sourceUrls"] = urls
    return event


def find_duplicate(event: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, Any] | None:
    tokens = tokenize(event["title"])
    urls = set(event.get("sourceUrls", []))
    for other in events:
        other_tokens = tokenize(other["title"])
        overlap = len(tokens & other_tokens) / max(1, len(tokens | other_tokens))
        if other["id"] == event["id"] or urls & set(other.get("sourceUrls", [])) or overlap >= 0.45:
            return other
    return None


def advance_forks(scenario: dict[str, Any]) -> list[str]:
    """Move each forecast's fork past real events that precede it; return skipped branch ids.

    Branches keep only events up to their fork, so without this they would ignore new history.
    """
    events = scenario["events"]
    skipped: list[str] = []
    for branch in scenario.get("branches", []):
        first_forecast = min(ev["date"] for ev in branch["events"])
        if events[-1]["date"] < first_forecast:
            branch["forkFromEventId"] = events[-1]["id"]
        else:
            skipped.append(branch["id"])
    return skipped


def promote(scenario: dict[str, Any], inbox: dict[str, Any], new_events: list[dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Return an updated copy of the scenario and the branches whose fork could not move."""
    if inbox.get("sourceMode") != "live":
        raise PromotionError(f"inbox holds {inbox.get('sourceMode')!r} data, not live news")
    if inbox.get("targetScenarioId") != scenario["id"]:
        raise PromotionError(f"inbox targets {inbox.get('targetScenarioId')!r}, not {scenario['id']!r}")

    result = copy.deepcopy(scenario)
    for event in new_events:
        duplicate = find_duplicate(event, result["events"])
        if duplicate:
            raise PromotionError(f"{event['id']}: looks like {duplicate['id']} already in the timeline ({duplicate['title']})")
        result["events"].append(event)
    result["events"].sort(key=lambda ev: ev["date"])
    return result, advance_forks(result)


def dump(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def check_valid(scenario: dict[str, Any]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "scenario.json"
        path.write_text(dump(scenario), encoding="utf-8")
        errors = validate_scenario(path)
    if errors:
        raise PromotionError("result is not a valid scenario:\n  - " + "\n  - ".join(errors))


def describe(candidate: dict[str, Any]) -> str:
    ev = candidate["event"]
    dirs = " ".join(f"{i['dim']}={i['dirA']},{i['dirB']}" for i in ev["impacts"])
    status = "UNDECIDED" if is_undecided(ev) else "ready"
    return f"{ev['id']}  {ev['date']}  {ev['level']}/{ev['regime']}  {dirs}  [{status}]\n    {ev['title']}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Write reviewed news candidates into the official scenario")
    parser.add_argument("ids", nargs="*", help="Candidate event ids to promote")
    parser.add_argument("--list", action="store_true", help="Show the candidates in the inbox")
    parser.add_argument("--dirs", nargs="+", default=[], metavar="DIM=A,B", help="Set directions (one event at a time)")
    parser.add_argument("--regime", choices=sorted(REGIMES), help="Set the regime (one event at a time)")
    parser.add_argument("--dry-run", action="store_true", help="Run every check without writing")
    parser.add_argument("--candidates", type=Path, default=REPO_ROOT / "data/news/latest_candidates.json")
    parser.add_argument("--scenario", type=Path, default=REPO_ROOT / "scenarios/us_cn_2022_2026.json")
    args = parser.parse_args()

    inbox = json.loads(args.candidates.read_text(encoding="utf-8"))
    candidates = {c["event"]["id"]: c for c in inbox.get("candidates", [])}
    if args.list or not args.ids:
        print(f"Inbox: {len(candidates)} candidate(s), source mode: {inbox.get('sourceMode')}")
        for cand in candidates.values():
            print(describe(cand))
        return 0

    try:
        ids = list(dict.fromkeys(args.ids))
        if (args.dirs or args.regime) and len(ids) > 1:
            raise PromotionError("--dirs and --regime apply to one event; promote it on its own")
        unknown = [i for i in ids if i not in candidates]
        if unknown:
            raise PromotionError(f"not in the inbox: {', '.join(unknown)}")
        events = [prepare_event(candidates[i], parse_dirs(args.dirs), args.regime) for i in ids]
        scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
        updated, skipped = promote(scenario, inbox, events)
        check_valid(updated)
    except PromotionError as exc:
        print(f"[REFUSED] {exc}", file=sys.stderr)
        return 1

    for ev in events:
        print(f"[{'CHECKED' if args.dry_run else 'PROMOTED'}] {ev['id']} {ev['date']} {ev['title']}")
    for branch_id in skipped:
        print(f"[WARN] Branch {branch_id} starts before the latest event; its fork was not moved", file=sys.stderr)
    if args.dry_run:
        return 0

    args.scenario.write_text(dump(updated), encoding="utf-8")
    if args.scenario.resolve().parent == REPO_ROOT / "scenarios":
        subprocess.run(["node", "--no-warnings", "scripts/build_web.mjs"], cwd=REPO_ROOT, check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
