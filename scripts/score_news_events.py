#!/usr/bin/env python3
"""Dual-Mode News Cluster -> GeopoliticalEvent Scorer (v2.1).

Zero third-party dependencies (Python 3.10+ stdlib only).

Scoring Modes:
  1. Gemini LLM Mode (automatic when `GEMINI_API_KEY` env var is set):
     Calls Gemini REST API with strict `responseMimeType: "application/json"`
     enforcing v1.0 scoring rules (Fix 1-4), anti-bias 3 perspectives (`a/b/n`),
     single-channel proxy feedback, and normalized `gamma == 1.0`.
  2. Deterministic Heuristic Fallback (automatic when no API key is set or
     `--force-heuristic` is passed):
     Zero-key domain classifier using entity clusters, cross-perspective source
     counts, and GDELT tone so CI & keyless deployments work reliably out of the box.

Guardrails applied to BOTH modes:
  - Filters out low-signal L1 rhetoric into `l1Digest` (never pollutes main timeline)
  - Normalizes `impacts[].gamma` to sum strictly to 1.0000
  - Strips duplicate direct D5 impacts whenever `proxyShifts` are present (Fix 3)
  - Validates all origin/arcs/proxyShift ISOs against the target scenario
  - Marks any L4 proposal with `requiresManualReview: true`
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from draft_event import LLM_EXTRACTION_PROMPT, normalize_gammas

VALID_DIMS = {"D1", "D2", "D3", "D4", "D5", "D6"}
VALID_LEVELS = {"L1", "L2", "L3", "L4"}
VALID_REGIMES = {"zero_sum", "lose_lose", "win_win", "unilateral"}

PROXY_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("TWN", ("taiwan", "tsmc", "taipei", "strait", "台灣")),
    ("PHL", ("philippines", "manila", "edca", "luzon", "south china sea", "菲律賓")),
    ("NLD", ("netherlands", "dutch", "asml", "荷蘭")),
    ("JPN", ("japan", "japanese", "tokyo", "日本")),
    ("KOR", ("korea", "korean", "seoul", "samsung", "hbm", "南韓")),
    ("SGP", ("singapore", "malacca", "新加坡")),
    ("IND", ("india", "indian", "delhi", "印度")),
    ("DEU", ("germany", "german", "eu ", "european union", "德國")),
    ("PAN", ("panama", "巴拿馬")),
    ("SAU", ("saudi", "riyadh", "沙烏地")),
    ("RUS", ("russia", "moscow", "arctic", "俄羅斯")),
]


def detect_proxies(text: str, valid_isos: set[str]) -> list[str]:
    lower = text.lower()
    found: list[str] = []
    for iso, keys in PROXY_KEYWORDS:
        if iso in valid_isos and any(k in lower for k in keys):
            found.append(iso)
    return found


def sanitize_event(
    event: dict[str, Any],
    cluster: dict[str, Any],
    valid_isos: set[str],
    scorer_mode: str,
) -> dict[str, Any]:
    """Enforce schema invariants and v1.0 Fix 1-4 guardrails on any drafted event."""
    level = event.get("level", "L2")
    if level not in VALID_LEVELS:
        level = "L2"

    regime = event.get("regime", "zero_sum")
    if regime not in VALID_REGIMES:
        regime = "zero_sum"

    mag = max(0.6, min(1.5, float(event.get("mag", 1.1))))
    cred = max(0.2, min(1.0, float(event.get("cred", cluster["estimatedCredibility"]))))

    origin = str(event.get("origin", "USA")).upper()
    if origin not in valid_isos:
        origin = "USA"

    arcs = [str(a).upper() for a in event.get("arcs", []) if str(a).upper() in valid_isos and str(a).upper() != origin]
    if not arcs:
        arcs = [iso for iso in ("USA", "CHN") if iso != origin and iso in valid_isos]

    raw_shifts = event.get("proxyShifts") or []
    proxy_shifts: list[dict[str, Any]] = []
    for ps in raw_shifts:
        iso = str(ps.get("iso", "")).upper()
        if iso in valid_isos and iso not in ("USA", "CHN"):
            proxy_shifts.append(
                {
                    "iso": iso,
                    "dSec": max(-40.0, min(40.0, float(ps.get("dSec", 0)))),
                    "dEco": max(-40.0, min(40.0, float(ps.get("dEco", 0)))),
                }
            )

    raw_impacts = [imp for imp in (event.get("impacts") or []) if imp.get("dim") in VALID_DIMS and float(imp.get("gamma", 0)) > 0]
    # Fix 3 Guardrail: avoid double-counting D5 directly when proxyShifts already model realignment
    if proxy_shifts and len(raw_impacts) > 1:
        filtered = [imp for imp in raw_impacts if imp["dim"] != "D5"]
        if filtered:
            raw_impacts = filtered

    if not raw_impacts:
        raw_impacts = [{"dim": "D2", "gamma": 1.0, "dirA": -1, "sigA": 0.4, "dirB": -1, "sigB": 0.5}]

    cleaned_impacts = normalize_gammas(
        [
            {
                "dim": imp["dim"],
                "gamma": float(imp["gamma"]),
                "dirA": int(max(-1, min(1, int(imp.get("dirA", 0))))),
                "sigA": round(max(0.0, min(1.0, float(imp.get("sigA", 0.5)))), 2),
                "dirB": int(max(-1, min(1, int(imp.get("dirB", 0))))),
                "sigB": round(max(0.0, min(1.0, float(imp.get("sigB", 0.5)))), 2),
            }
            for imp in raw_impacts
        ]
    )

    persp = event.get("perspectives") or {}
    perspectives = {
        "a": str(persp.get("a") or f"美方視角：關注「{event.get('title', cluster['leadTitle'])}」對安全與關鍵科技優勢之影響。"),
        "b": str(persp.get("b") or f"中方視角：評估「{event.get('title', cluster['leadTitle'])}」之反制空間與自主替代進度。"),
        "n": str(persp.get("n") or f"客觀拆解：彙整 {cluster['sourceCount']} 家媒體報導（覆蓋 {', '.join(cluster['stanceCoverage'])}），已套用 v1.0 防偏誤與單一管道規範。"),
    }

    sanitized: dict[str, Any] = {
        "id": str(event.get("id") or f"NEWS_{cluster['clusterId']}"),
        "date": str(event.get("date") or cluster["date"]),
        "title": str(event.get("title") or cluster["leadTitle"]),
        "level": level,
        "category": str(event.get("category") or "realtime_news"),
        "regime": regime,
        "mag": round(mag, 2),
        "cred": round(cred, 2),
        "origin": origin,
        "arcs": arcs[:4],
        "impacts": cleaned_impacts,
        "proxyShifts": proxy_shifts,
        "perspectives": perspectives,
        "sources": list(dict.fromkeys(list(event.get("sources") or []) + cluster["sources"]))[:5],
    }

    return {
        "clusterId": cluster["clusterId"],
        "scorerMode": scorer_mode,
        "sourceCount": cluster["sourceCount"],
        "stanceCoverage": cluster["stanceCoverage"],
        "requiresManualReview": level == "L4" or scorer_mode == "heuristic",
        "reviewWarning": "L4 歷史轉折層級（半衰期 1800 天）須經人工覆核" if level == "L4" else (
            "由零金鑰規則引擎自動產出草稿，建議合併前快速核對三視角敘述" if scorer_mode == "heuristic" else ""
        ),
        "articleUrls": [a.get("url", "") for a in cluster.get("articles", []) if a.get("url")],
        "event": sanitized,
    }


def score_with_heuristic(cluster: dict[str, Any], valid_isos: set[str]) -> dict[str, Any]:
    """Deterministic zero-key domain classifier for CI & keyless runs."""
    blob = " ".join(
        [cluster["leadTitle"]] + [f"{a.get('title', '')} {a.get('summary', '')}" for a in cluster.get("articles", [])]
    ).lower()
    ents = set(cluster.get("entities", []))
    proxies = detect_proxies(blob, valid_isos)

    # Filter routine single-source rhetoric as L1
    rhetoric_only = (
        cluster["sourceCount"] < 2
        and any(k in blob for k in ("rhetoric", "commentary", "warns", "verbal", "opinion", "ahead of talks"))
        and not any(k in blob for k in ("sanction", "export control", "deploy", "tariff", "launch", "pact", "bill"))
    )
    if rhetoric_only:
        level = "L1"
    elif cluster["sourceCount"] >= 3 and any(k in blob for k in ("export control", "export restrictions", "tariff", "sanction", "pact", "breakthrough", "launch")):
        level = "L3"
    else:
        level = "L2"

    # Domain routing across D1-D6
    impacts: list[dict[str, Any]] = []
    proxy_shifts: list[dict[str, Any]] = []
    category = "diplomacy_proxy"
    regime = "zero_sum"
    mag = 1.25 if level == "L3" else 1.10
    origin = proxies[0] if proxies else "USA"

    if ents & {"semiconductor", "chip", "chips", "euv", "asml", "photonics", "optical", "quantum", "ai", "compute"}:
        if any(k in blob for k in ("export control", "export restrictions", "tightens", "ban", "sanction", "restrict")):
            category = "export_control_sanction"
            regime = "lose_lose"
            impacts = [
                {"dim": "D1", "gamma": 0.60, "dirA": 1, "sigA": 0.70, "dirB": -1, "sigB": 0.90},
                {"dim": "D2", "gamma": 0.40, "dirA": -1, "sigA": 0.35, "dirB": -1, "sigB": 0.80},
            ]
            for iso in proxies[:2]:
                proxy_shifts.append({"iso": iso, "dSec": 4, "dEco": 6})
        else:
            category = "frontier_tech"
            regime = "win_win"
            impacts = [
                {"dim": "D1", "gamma": 0.70, "dirA": 1, "sigA": 0.75, "dirB": 1, "sigB": 0.65},
                {"dim": "D2", "gamma": 0.30, "dirA": 1, "sigA": 0.50, "dirB": 1, "sigB": 0.50},
            ]
    elif ents & {"philippines", "taiwan", "edca", "drone", "drones"} or "patrol" in blob or "drill" in blob:
        category = "military_proxy"
        regime = "zero_sum"
        impacts = [
            {"dim": "D4", "gamma": 1.00, "dirA": 1, "sigA": 0.60, "dirB": -1, "sigB": 0.50},
        ]
        if proxies:
            proxy_shifts.append({"iso": proxies[0], "dSec": 8, "dEco": 2})
    elif ents & {"starlink", "starshield", "qianfan", "satellite", "spacex", "tiangong"}:
        category = "space_tech_mil"
        regime = "win_win"
        impacts = [
            {"dim": "D1", "gamma": 0.50, "dirA": 1, "sigA": 0.85, "dirB": 1, "sigB": 0.50},
            {"dim": "D4", "gamma": 0.50, "dirA": 1, "sigA": 0.80, "dirB": 1, "sigB": 0.45},
        ]
    elif ents & {"tariff", "tariffs", "sanction", "sanctions", "shipbuilding"}:
        category = "export_control_sanction"
        regime = "lose_lose"
        impacts = [
            {"dim": "D2", "gamma": 0.75, "dirA": -1, "sigA": 0.50, "dirB": -1, "sigB": 0.80},
            {"dim": "D6", "gamma": 0.25, "dirA": -1, "sigA": 0.30, "dirB": -1, "sigB": 0.45},
        ]
    elif ents & {"nuclear", "smr", "grid", "rare", "earth", "lithium"}:
        category = "energy_logistics"
        regime = "zero_sum"
        impacts = [
            {"dim": "D3", "gamma": 0.65, "dirA": 1, "sigA": 0.60, "dirB": 1, "sigB": 0.70},
            {"dim": "D2", "gamma": 0.35, "dirA": 1, "sigA": 0.45, "dirB": 1, "sigB": 0.55},
        ]
    elif ents & {"biotech", "biosecure", "pharma"}:
        category = "biotech_policy"
        regime = "lose_lose"
        impacts = [
            {"dim": "D2", "gamma": 0.60, "dirA": -1, "sigA": 0.35, "dirB": -1, "sigB": 0.75},
            {"dim": "D1", "gamma": 0.40, "dirA": 1, "sigA": 0.45, "dirB": -1, "sigB": 0.65},
        ]
    else:
        category = "media_cognitive" if (ents & {"tiktok", "bytedance"}) else "diplomacy_proxy"
        impacts = [
            {"dim": "D6", "gamma": 0.60, "dirA": 1, "sigA": 0.45, "dirB": -1, "sigB": 0.45},
            {"dim": "D2", "gamma": 0.40, "dirA": -1, "sigA": 0.25, "dirB": -1, "sigB": 0.35},
        ]

    draft = {
        "id": f"NEWS_{cluster['clusterId']}",
        "date": cluster["date"],
        "title": f"[自動擷取] {cluster['leadTitle']}",
        "level": level,
        "category": category,
        "regime": regime,
        "mag": mag,
        "cred": cluster["estimatedCredibility"],
        "origin": origin,
        "arcs": list(dict.fromkeys(["USA", "CHN"] + proxies[:2])),
        "impacts": impacts,
        "proxyShifts": proxy_shifts,
        "perspectives": {
            "a": f"美方視角：針對「{cluster['leadTitle']}」強調安全護欄、盟友協作與關鍵技術優勢。",
            "b": f"中方視角：針對「{cluster['leadTitle']}」強調自主替代、供應鏈韌性與對等反制。",
            "n": f"客觀拆解：綜合 {cluster['sourceCount']} 家媒體（{', '.join(cluster['sources'])}）交叉比對，判定為 {level}／{regime}（可信度 {cluster['estimatedCredibility']:.2f}）。",
        },
        "sources": cluster["sources"],
    }
    return sanitize_event(draft, cluster, valid_isos, scorer_mode="heuristic")


def score_with_gemini(
    cluster: dict[str, Any],
    valid_isos: set[str],
    api_key: str,
    model: str,
) -> dict[str, Any]:
    """Call Gemini REST API with JSON output mode to produce rich Traditional Chinese 3-perspective event."""
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    articles_brief = "\n".join(
        f"- [{a['stance']} | {a['source']}] {a['title']}: {a.get('summary', '')}"
        for a in cluster.get("articles", [])[:6]
    )
    user_prompt = (
        f"{LLM_EXTRACTION_PROMPT}\n\n"
        f"Write `title` and `perspectives.a/b/n` in Traditional Chinese (Taiwan).\n"
        f"Allowed ISO3 codes: {', '.join(sorted(valid_isos))}.\n"
        f"Use id='NEWS_{cluster['clusterId']}', date='{cluster['date']}', cred={cluster['estimatedCredibility']}.\n"
        f"Cluster articles ({cluster['sourceCount']} sources, stances={cluster['stanceCoverage']}):\n"
        f"{articles_brief}\n"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        resp_data = json.loads(resp.read().decode("utf-8"))

    text = resp_data["candidates"][0]["content"]["parts"][0]["text"]
    # Strip optional markdown code fence if returned
    text = re.sub(r"^```json\s*|\s*```$", "", text.strip())
    parsed = json.loads(text)
    return sanitize_event(parsed, cluster, valid_isos, scorer_mode=f"gemini:{model}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Score news clusters into schema-valid GeopoliticalEvent candidates")
    parser.add_argument("--clusters", type=Path, default=Path("data/news/raw_clusters.json"))
    parser.add_argument("--scenario", type=Path, default=Path("scenarios/us_cn_2022_2026.json"))
    parser.add_argument("--out", type=Path, default=Path("data/news/latest_candidates.json"))
    parser.add_argument("--max-candidates", type=int, default=3)
    parser.add_argument("--force-heuristic", action="store_true", help="Always use zero-key heuristic scorer")
    args = parser.parse_args()

    raw = json.loads(args.clusters.read_text(encoding="utf-8"))
    scenario = json.loads(args.scenario.read_text(encoding="utf-8"))
    valid_isos = set(scenario.get("proxies", {}).keys())

    api_key = "" if args.force_heuristic else os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

    candidates: list[dict[str, Any]] = []
    l1_digest: list[dict[str, Any]] = []

    for cl in raw.get("clusters", []):
        scored: dict[str, Any]
        if api_key:
            try:
                scored = score_with_gemini(cl, valid_isos, api_key, model)
            except (urllib.error.URLError, KeyError, ValueError, TimeoutError) as exc:
                print(f"[WARN] Gemini scoring failed for {cl['clusterId']} ({exc}); falling back to heuristic", file=sys.stderr)
                scored = score_with_heuristic(cl, valid_isos)
        else:
            scored = score_with_heuristic(cl, valid_isos)

        if scored["event"]["level"] == "L1":
            l1_digest.append(scored)
        elif len(candidates) < args.max_candidates:
            candidates.append(scored)

    output = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "sourceMode": raw.get("mode", "unknown"),
        "scorerEngine": f"gemini:{model}" if api_key else "heuristic",
        "targetScenarioId": scenario["id"],
        "candidateCount": len(candidates),
        "l1DigestCount": len(l1_digest),
        "candidates": candidates,
        "l1Digest": l1_digest,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[SCORE] engine={output['scorerEngine']} candidates(L2+)={output['candidateCount']} "
        f"l1Digest={output['l1DigestCount']} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
