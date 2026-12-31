#!/usr/bin/env python3
"""Structured News-to-Event Draft Authoring CLI (v1.2 Route A).

Helps analysts or LLM pipelines convert a news event into a schema-compliant
`GeopoliticalEvent` JSON object with:
- Automatic cross-dimension `gamma` normalization (guaranteed sum == 1.0)
- Mandatory three-perspective anti-bias fields (`a`, `b`, `n`)
- Built-in `--print-llm-prompt` mode emitting a strict extraction system prompt
  grounded in `schemas/scenario.schema.json`

Examples:
  python3 scripts/draft_event.py --print-llm-prompt
  python3 scripts/draft_event.py \\
    --id E13 --date 2026-03-18 \\
    --title "Joint Subsea Optical Cable Security Pact" \\
    --level L3 --category frontier_tech --regime zero_sum \\
    --origin JPN --arcs USA,TWN,PHL \\
    --impact D1:0.6:1:0.8:-1:0.5 --impact D4:0.4:1:0.6:-1:0.4 \\
    --proxy-shift JPN:5:4 --source "Reuters" --source "Nikkei"
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_DIMS = {"D1", "D2", "D3", "D4", "D5", "D6"}
VALID_LEVELS = {"L1", "L2", "L3", "L4"}
VALID_REGIMES = {"zero_sum", "lose_lose", "win_win", "unilateral"}

LLM_EXTRACTION_PROMPT = """You are a neutral geopolitical intelligence analyst converting a news report
into a strict JSON event for `CompetitionSimulatorGeopoliticworld` (schema v1.0).

Return ONLY a single valid JSON object matching these hard constraints:
1. Required fields: id, date (YYYY-MM-DD), title, level (L1|L2|L3|L4), category,
   regime (zero_sum|lose_lose|win_win|unilateral), mag (0.6..1.5), cred (0.2..1.0),
   origin (ISO3), arcs (ISO3[]), impacts, proxyShifts, perspectives {a, b, n}, sources.
2. Impact rules:
   - Each impact has: {dim: D1..D6, gamma: (0..1], dirA: -1|0|1, sigA: 0..1, dirB: -1|0|1, sigB: 0..1}.
   - The sum of all `impacts[].gamma` MUST equal 1.0000 exactly.
   - If the event hurts both powers (e.g., tariffs/sanctions), set regime="lose_lose" and dirA=-1, dirB=-1.
   - Single-Channel Proxy Rule (Fix 3): if diplomatic/proxy realignment is captured via `proxyShifts`,
     do NOT duplicate D5 impact directly inside `impacts`.
3. Anti-Bias Rule:
   - `perspectives.a`: Side A strategic framing (1-2 concise sentences)
   - `perspectives.b`: Side B strategic framing (1-2 concise sentences)
   - `perspectives.n`: Neutral structural breakdown stating trade-offs and uncertainties.
"""


def parse_impact(spec: str) -> dict[str, Any]:
    """Parse `DIM:weight:dirA:sigA:dirB:sigB`, e.g. `D1:0.6:1:0.8:-1:0.5`."""
    parts = spec.split(":")
    if len(parts) != 6:
        raise ValueError(f"Invalid --impact spec {spec!r}; expected DIM:weight:dirA:sigA:dirB:sigB")
    dim, raw_w, dir_a, sig_a, dir_b, sig_b = parts
    if dim not in VALID_DIMS:
        raise ValueError(f"Invalid dimension {dim!r}")
    w = float(raw_w)
    if w <= 0:
        raise ValueError(f"Impact weight must be > 0, got {w}")
    da, db = int(dir_a), int(dir_b)
    if da not in (-1, 0, 1) or db not in (-1, 0, 1):
        raise ValueError("dirA and dirB must be -1, 0, or 1")
    sa, sb = float(sig_a), float(sig_b)
    if not (0.0 <= sa <= 1.0 and 0.0 <= sb <= 1.0):
        raise ValueError("sigA and sigB must be within [0, 1]")
    return {"dim": dim, "gamma": w, "dirA": da, "sigA": sa, "dirB": db, "sigB": sb}


def normalize_gammas(impacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    total = sum(float(i["gamma"]) for i in impacts)
    if total <= 0:
        raise ValueError("Total gamma weight must be positive")
    normalized: list[dict[str, Any]] = []
    running = 0.0
    for idx, imp in enumerate(impacts):
        if idx == len(impacts) - 1:
            g = round(1.0 - running, 4)
        else:
            g = round(float(imp["gamma"]) / total, 4)
            running += g
        normalized.append({**imp, "gamma": g})
    return normalized


def parse_proxy_shift(spec: str) -> dict[str, Any]:
    """Parse `ISO:dSec:dEco`, e.g. `PHL:12:6`."""
    parts = spec.split(":")
    if len(parts) != 3:
        raise ValueError(f"Invalid --proxy-shift spec {spec!r}; expected ISO:dSec:dEco")
    iso, d_sec, d_eco = parts
    return {"iso": iso.upper(), "dSec": float(d_sec), "dEco": float(d_eco)}


def build_event_draft(args: argparse.Namespace) -> dict[str, Any]:
    impacts = normalize_gammas([parse_impact(s) for s in args.impact])
    proxy_shifts = [parse_proxy_shift(s) for s in (args.proxy_shift or [])]
    arcs = [c.strip().upper() for c in args.arcs.split(",") if c.strip()] if args.arcs else []

    event: dict[str, Any] = {
        "id": args.id,
        "date": args.date,
        "title": args.title,
        "level": args.level,
        "category": args.category,
        "regime": args.regime,
        "mag": max(0.6, min(1.5, float(args.mag))),
        "cred": max(0.2, min(1.0, float(args.cred))),
        "origin": args.origin.upper(),
        "arcs": arcs,
        "impacts": impacts,
        "proxyShifts": proxy_shifts,
        "perspectives": {
            "a": args.view_a or f"Side A view on: {args.title}",
            "b": args.view_b or f"Side B view on: {args.title}",
            "n": args.view_n or f"Neutral breakdown of {args.title} ({args.level}, {args.regime}).",
        },
        "sources": args.source or ["Analyst Draft"],
    }
    if args.is_anchor:
        event["isAnchor"] = True
    if args.stage:
        event["stage"] = args.stage
    return event


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft a schema-valid geopolitical event JSON")
    parser.add_argument("--print-llm-prompt", action="store_true", help="Print LLM extraction system prompt and exit")
    parser.add_argument("--id", default="E_NEW")
    parser.add_argument("--date", default="2026-01-01")
    parser.add_argument("--title", default="Sample Geopolitical Event")
    parser.add_argument("--stage", default=None)
    parser.add_argument("--level", choices=sorted(VALID_LEVELS), default="L2")
    parser.add_argument("--category", default="diplomacy_proxy")
    parser.add_argument("--regime", choices=sorted(VALID_REGIMES), default="zero_sum")
    parser.add_argument("--mag", type=float, default=1.0)
    parser.add_argument("--cred", type=float, default=0.85)
    parser.add_argument("--is-anchor", action="store_true")
    parser.add_argument("--origin", default="USA")
    parser.add_argument("--arcs", default="CHN")
    parser.add_argument("--impact", action="append", default=[], help="DIM:weight:dirA:sigA:dirB:sigB (repeatable)")
    parser.add_argument("--proxy-shift", action="append", default=[], help="ISO:dSec:dEco (repeatable)")
    parser.add_argument("--view-a", default="")
    parser.add_argument("--view-b", default="")
    parser.add_argument("--view-n", default="")
    parser.add_argument("--source", action="append", default=[])
    parser.add_argument("--append-to", type=Path, default=None, help="Append drafted event into target scenario JSON")
    args = parser.parse_args()

    if args.print_llm_prompt:
        print(LLM_EXTRACTION_PROMPT.strip())
        return 0

    if not args.impact:
        parser.error("Provide at least one --impact DIM:weight:dirA:sigA:dirB:sigB (or use --print-llm-prompt)")

    event = build_event_draft(args)
    if args.append_to is not None:
        scenario = json.loads(args.append_to.read_text(encoding="utf-8"))
        scenario["events"].append(event)
        scenario["events"].sort(key=lambda e: e["date"])
        args.append_to.write_text(json.dumps(scenario, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Appended {event['id']} into {args.append_to}", file=sys.stderr)

    print(json.dumps(event, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
