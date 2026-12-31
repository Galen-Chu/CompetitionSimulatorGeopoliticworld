#!/usr/bin/env python3
"""Posterior Hard-Data Meta-Calibration CLI (v1.0).

Compares news-predicted score drift (ΔN_pred) against newly released hard-data
structural observations (B_obs - B_0) and computes bounded directional updates
for event-category weights w'_cat in [0.70, 1.30].

Usage:
  python3 scripts/calibrate_weights.py --demo
  python3 scripts/calibrate_weights.py --scenario scenarios/us_cn_2022_2026.json --b-obs 85.4
  python3 scripts/calibrate_weights.py --scenario scenarios/us_cn_2022_2026.json --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def run_meta_calibration(
    config: dict[str, Any],
    b_obs_override: float | None = None,
    eta: float = 0.20,
    min_w: float = 0.70,
    max_w: float = 1.30,
) -> dict[str, Any]:
    items = config["items"]
    b0 = float(config["b0"])
    b_obs = float(config["bObsDefault"] if b_obs_override is None else b_obs_override)

    dn_pred = sum(float(i["contrib"]) for i in items)
    b_pred = b0 + dn_pred
    db_obs = b_obs - b0
    residual = db_obs - dn_pred

    total_abs = sum(abs(float(i["contrib"])) for i in items) or 1.0
    avg_abs = total_abs / max(1, len(items))

    updates = []
    for item in items:
        contrib = float(item["contrib"])
        w_old = float(item["wOld"])
        sign = 1.0 if contrib > 0 else (-1.0 if contrib < 0 else 0.0)
        step = eta * (residual / total_abs) * sign * (abs(contrib) / avg_abs)
        w_new = max(min_w, min(max_w, w_old * (1.0 + step)))
        updates.append(
            {
                "cat": item["cat"],
                "contrib": contrib,
                "wOld": w_old,
                "wNew": round(w_new, 4),
                "deltaPct": round((w_new - w_old) * 100.0, 2),
                "absRate": float(item["absRate"]),
            }
        )

    return {
        "period": config["period"],
        "targetLabel": config["targetLabel"],
        "b0": b0,
        "dnPred": round(dn_pred, 4),
        "bPred": round(b_pred, 4),
        "bObs": b_obs,
        "dBObs": round(db_obs, 4),
        "residual": round(residual, 4),
        "updates": updates,
    }


def print_report(scenario_id: str, res: dict[str, Any]) -> None:
    print(f"=== Meta-Calibration: {scenario_id} ({res['period']}) ===")
    print(f"Target   : {res['targetLabel']}")
    print(
        f"Scores   : B0={res['b0']:.2f} | ΔN_pred={res['dnPred']:+.2f} -> B_pred={res['bPred']:.2f} "
        f"| B_obs={res['bObs']:.2f} | Residual ε={res['residual']:+.2f}"
    )
    print(f"{'Category':<30} {'Contrib':>8} {'w_old':>7} {'w_new':>7} {'Δ%':>8} {'Absorb':>7}")
    print("-" * 74)
    for u in res["updates"]:
        print(
            f"{u['cat']:<30} {u['contrib']:>+8.2f} {u['wOld']:>7.3f} "
            f"{u['wNew']:>7.3f} {u['deltaPct']:>+7.2f}% {int(u['absRate']*100):>6d}%"
        )
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description="Bipolar Geopolitics Meta-Calibration CLI")
    parser.add_argument("--demo", action="store_true", help="Run demo calibration on all built-in scenarios")
    parser.add_argument("--scenario", type=Path, help="Path to a scenario JSON file")
    parser.add_argument("--b-obs", type=float, default=None, help="Override hard-data observed score B_obs")
    parser.add_argument("--eta", type=float, default=0.20, help="Learning rate eta (default: 0.20)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output instead of table")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    targets: list[Path] = []
    if args.demo or args.scenario is None:
        targets = sorted((repo_root / "scenarios").glob("*.json"))
    else:
        targets = [args.scenario]

    results = []
    for path in targets:
        data = json.loads(path.read_text(encoding="utf-8"))
        calib = data.get("calibration")
        if not calib:
            continue
        res = run_meta_calibration(calib, b_obs_override=args.b_obs, eta=args.eta)
        results.append({"scenarioId": data["id"], **res})
        if not args.json:
            print_report(data["id"], res)

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
