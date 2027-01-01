#!/usr/bin/env python3
"""Real-Time News Ingestor, Multi-Perspective Clusterer & Deduplicator (v2.1).

Zero third-party dependencies (Python 3.10+ stdlib only).

Fetches US-China geopolitical, technology, supply-chain, energy, space, and
military news from:
  1. GDELT 2.0 Doc API (keyless, near real-time global index)
  2. Multi-perspective RSS/Atom feeds (Western, Asia-Pacific, Global Tech/Energy)

Then clusters overlapping reports within the lookback window, deduplicates against
existing events in `scenarios/us_cn_2022_2026.json`, computes cross-perspective
credibility (`cred`), and emits clustered candidate records ready for
`scripts/score_news_events.py`.

Usage:
  python3 scripts/ingest_news.py --offline-demo --out data/news/raw_clusters.json
  python3 scripts/ingest_news.py --live --lookback-hours 36 --out data/news/raw_clusters.json
"""

from __future__ import annotations

import argparse
import email.utils
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

USER_AGENT = "CompetitionSimulatorGeopoliticworld/2.1 (+https://github.com/Galen-Chu/CompetitionSimulatorGeopoliticworld)"

# Curated multi-perspective keyless RSS feeds
RSS_FEEDS: list[dict[str, str]] = [
    {"id": "bbc_asia", "name": "BBC News Asia", "stance": "western", "url": "https://feeds.bbci.co.uk/news/world/asia/rss.xml"},
    {"id": "spacenews", "name": "SpaceNews", "stance": "global_tech", "url": "https://spacenews.com/feed/"},
    {"id": "scmp_china", "name": "SCMP China", "stance": "asia_pacific", "url": "https://www.scmp.com/rss/4/feed"},
    {"id": "focus_taiwan", "name": "Focus Taiwan / CNA", "stance": "asia_pacific", "url": "https://feeds.feedburner.com/rsscna/engnews"},
]

# GDELT syntax: a space means AND, and OR groups cannot be nested. Long queries are
# rejected with a plain-text error, so keep this short; is_relevant_article() refines.
GDELT_QUERY = (
    '("United States" OR Washington OR Trump) (China OR Beijing) '
    '(semiconductor OR chips OR satellite OR tariff OR sanctions OR Taiwan '
    'OR Philippines OR drone OR nuclear OR "rare earth") sourcelang:english'
)

STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "into", "over", "after", "amid",
    "says", "said", "will", "have", "has", "are", "was", "were", "new", "more",
    "than", "about", "this", "their", "its", "us", "u.s.", "china", "chinese",
    "american", "beijing", "washington", "report", "reports", "news",
}

HIGH_SIGNAL_ENTITIES = {
    "semiconductor", "chip", "chips", "euv", "asml", "tsmc", "nvidia", "huawei",
    "deepseek", "quantum", "photonics", "optical", "starlink", "starshield", "qianfan",
    "satellite", "spacex", "tiangong", "tariff", "tariffs", "sanction", "sanctions",
    "export", "control", "biotech", "biosecure", "pharma", "drone", "drones",
    "shipbuilding", "rare", "earth", "lithium", "nuclear", "smr", "grid",
    "taiwan", "philippines", "edca", "malacca", "panama", "arctic", "asean",
    "tiktok", "bytedance", "ai", "compute", "nato", "aukus", "quad", "brics",
}

# Deterministic offline fixture demonstrating:
# - Cluster 1: 3-source cross-perspective L3 tech/supply-chain event (high cred)
# - Cluster 2: 2-source Asia-Pacific/Western L2 South China Sea proxy event
# - Cluster 3: 1-source L1 rhetoric item (will be filtered into L1 digest, not main timeline)
OFFLINE_ARTICLES: list[dict[str, Any]] = [
    {
        "title": "US tightens silicon photonics and advanced AI packaging export controls on China",
        "url": "https://example.org/reuters-photonics-controls",
        "source": "Reuters",
        "stance": "western",
        "publishedAt": "2026-03-20T08:15:00Z",
        "summary": "Washington expanded export restrictions covering co-packaged optical interconnects and HBM4 equipment alongside Dutch and Japanese alignment.",
        "tone": -4.2,
    },
    {
        "title": "Beijing vows countermeasures as Washington targets optical AI chip packaging supply chain",
        "url": "https://example.org/scmp-optical-packaging",
        "source": "SCMP",
        "stance": "asia_pacific",
        "publishedAt": "2026-03-20T11:30:00Z",
        "summary": "Chinese commerce officials criticized new US photonics export controls while domestic foundries accelerated sovereign optical interconnect standards.",
        "tone": -3.8,
    },
    {
        "title": "ASML and Taiwan foundry partners weigh compliance costs of new AI optical packaging export rules",
        "url": "https://example.org/ieee-photonics-compliance",
        "source": "IEEE Spectrum",
        "stance": "global_tech",
        "publishedAt": "2026-03-20T14:05:00Z",
        "summary": "Industry analysts warn US and allied toolmakers face near-term revenue headwinds even as export restrictions widen the frontier compute gap.",
        "tone": -1.5,
    },
    {
        "title": "Philippines and US expand joint maritime drone surveillance patrols in South China Sea",
        "url": "https://example.org/ap-phl-drone-patrols",
        "source": "AP News",
        "stance": "western",
        "publishedAt": "2026-03-21T04:20:00Z",
        "summary": "Manila and Washington deployed autonomous maritime surface drones near Luzon Strait to monitor gray-zone coast guard operations.",
        "tone": -2.9,
    },
    {
        "title": "China coast guard stages counter-drills as US-Philippines deploy maritime drone network",
        "url": "https://example.org/cna-scs-drones",
        "source": "Focus Taiwan / CNA",
        "stance": "asia_pacific",
        "publishedAt": "2026-03-21T07:45:00Z",
        "summary": "Regional observers note Manila deepens security alignment with Washington while ASEAN trade ties with Beijing remain resilient.",
        "tone": -2.4,
    },
    {
        "title": "Lawmakers trade sharp rhetoric ahead of upcoming bilateral trade talks",
        "url": "https://example.org/opinion-rhetoric",
        "source": "Single Opinion Outlet",
        "stance": "western",
        "publishedAt": "2026-03-21T10:00:00Z",
        "summary": "Routine political commentary and verbal warnings without binding legislation or executive action.",
        "tone": -1.0,
    },
]


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9\u4e00-\u9fff]{2,}", text.lower())
    return {w for w in words if w not in STOPWORDS}


def extract_entities(text: str) -> set[str]:
    return tokenize(text) & HIGH_SIGNAL_ENTITIES


CHINA_SIDE_RE = re.compile(r"\b(?:china|chinese|beijing|pla|taiwan|taiwanese)\b|中共|中國", re.IGNORECASE)
US_SIDE_RE = re.compile(r"\b(?:united states|washington|pentagon|white house)\b|\bu\.s\.|美國|美方", re.IGNORECASE)
US_ACRONYM_RE = re.compile(r"\bUS\b")  # case-sensitive so the pronoun "us" does not match


def is_relevant_article(article: dict[str, Any]) -> bool:
    text = f"{article.get('title', '')} {article.get('summary', '')}"
    has_us = bool(US_SIDE_RE.search(text) or US_ACRONYM_RE.search(text))
    return has_us and bool(CHINA_SIDE_RE.search(text)) and bool(extract_entities(text))


def parse_gdelt_payload(body: str) -> dict[str, Any]:
    """Parse a GDELT response, surfacing its plain-text errors (sent with HTTP 200)."""
    try:
        payload = json.loads(body, strict=False)
    except json.JSONDecodeError:
        detail = re.sub(r"\s+", " ", body).strip()[:200] or "empty response"
        raise ValueError(f"non-JSON response: {detail}") from None
    if not isinstance(payload, dict):
        raise ValueError(f"unexpected JSON {type(payload).__name__}")
    return payload


def fetch_gdelt_body(req: urllib.request.Request, attempts: int = 3, wait_seconds: float = 10.0) -> str:
    """Fetch with spaced retries: GDELT allows one request per 5 seconds per IP (HTTP 429)."""
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            permanent = isinstance(exc, urllib.error.HTTPError) and exc.code != 429 and exc.code < 500
            if permanent or attempt == attempts:
                raise
            time.sleep(wait_seconds)
    raise AssertionError("unreachable")


def fetch_gdelt_articles(lookback_hours: int = 36, max_records: int = 40) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "query": GDELT_QUERY,
            "mode": "ArtList",
            "maxrecords": str(max_records),
            "format": "json",
            "timespan": f"{lookback_hours}h",
            "sort": "HybridRel",
        }
    )
    url = f"https://api.gdeltproject.org/api/v2/doc/doc?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    payload = parse_gdelt_payload(fetch_gdelt_body(req))
    out: list[dict[str, Any]] = []
    for art in payload.get("articles", []) or []:
        title = str(art.get("title", "")).strip()
        if not title:
            continue
        seendate = str(art.get("seendate", ""))
        pub_iso = datetime.now(timezone.utc).isoformat()
        if re.match(r"^\d{8}T\d{6}Z$", seendate):
            pub_iso = f"{seendate[0:4]}-{seendate[4:6]}-{seendate[6:8]}T{seendate[9:11]}:{seendate[11:13]}:{seendate[13:15]}Z"
        domain = str(art.get("domain", "GDELT"))
        stance = "asia_pacific" if any(k in domain for k in ("scmp", "nikkei", "focustaiwan", "straitstimes", "chinadaily", "globaltimes", "xinhua")) else "western"
        out.append(
            {
                "title": title,
                "url": str(art.get("url", "")),
                "source": domain,
                "stance": stance,
                "publishedAt": pub_iso,
                "summary": title,
                "tone": float(art.get("tone", 0.0) or 0.0),
            }
        )
    return out


def fetch_rss_articles(feed: dict[str, str], cutoff: datetime) -> list[dict[str, Any]]:
    req = urllib.request.Request(feed["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=12) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry")
    out: list[dict[str, Any]] = []
    for item in items[:30]:
        title = (item.findtext("title") or item.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or item.findtext("{http://www.w3.org/2005/Atom}summary") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", desc)
        pub_raw = item.findtext("pubDate") or item.findtext("{http://www.w3.org/2005/Atom}updated") or ""
        pub_dt = datetime.now(timezone.utc)
        if pub_raw:
            try:
                parsed = email.utils.parsedate_to_datetime(pub_raw)
                pub_dt = parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
            except Exception:
                pass
        if pub_dt < cutoff or not title:
            continue
        art = {
            "title": title,
            "url": link,
            "source": feed["name"],
            "stance": feed["stance"],
            "publishedAt": pub_dt.isoformat().replace("+00:00", "Z"),
            "summary": desc[:320],
            "tone": 0.0,
        }
        if is_relevant_article(art):
            out.append(art)
    return out


def cluster_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    clusters: list[dict[str, Any]] = []
    for art in articles:
        toks = tokenize(art["title"])
        ents = extract_entities(f"{art['title']} {art.get('summary', '')}")
        matched = None
        for cl in clusters:
            union = toks | cl["_tokens"]
            jaccard = len(toks & cl["_tokens"]) / max(1, len(union))
            shared_ents = len(ents & cl["_entities"])
            if jaccard >= 0.24 or shared_ents >= 2:
                matched = cl
                break
        if matched is None:
            clusters.append(
                {
                    "_tokens": set(toks),
                    "_entities": set(ents),
                    "articles": [art],
                }
            )
        else:
            matched["articles"].append(art)
            matched["_tokens"] |= toks
            matched["_entities"] |= ents

    formatted: list[dict[str, Any]] = []
    for cl in clusters:
        arts = cl["articles"]
        sources = sorted({a["source"] for a in arts})
        stances = sorted({a["stance"] for a in arts})
        latest_date = max(a["publishedAt"][:10] for a in arts)
        lead_title = arts[0]["title"]
        cid = "CL_" + hashlib.sha1(f"{latest_date}:{lead_title.lower()}".encode("utf-8")).hexdigest()[:8].upper()

        # Cross-perspective anti-bias credibility heuristic
        if len(sources) >= 3 and len(stances) >= 2:
            cred = 0.90
        elif len(sources) >= 2 and len(stances) >= 2:
            cred = 0.80
        elif len(sources) >= 2:
            cred = 0.72
        else:
            cred = 0.55

        avg_tone = sum(float(a.get("tone", 0.0)) for a in arts) / max(1, len(arts))
        formatted.append(
            {
                "clusterId": cid,
                "date": latest_date,
                "leadTitle": lead_title,
                "entities": sorted(cl["_entities"]),
                "sourceCount": len(sources),
                "sources": sources,
                "stanceCoverage": stances,
                "estimatedCredibility": cred,
                "avgTone": round(avg_tone, 2),
                "articles": arts,
            }
        )

    formatted.sort(key=lambda c: (c["sourceCount"], len(c["stanceCoverage"])), reverse=True)
    return formatted


def deduplicate_against_scenario(
    clusters: list[dict[str, Any]], scenario_path: Path
) -> list[dict[str, Any]]:
    if not scenario_path.exists():
        return clusters
    scenario = json.loads(scenario_path.read_text(encoding="utf-8"))
    existing_events = scenario.get("events", [])
    kept: list[dict[str, Any]] = []
    for cl in clusters:
        cl_tokens = tokenize(cl["leadTitle"])
        is_dup = False
        for ev in existing_events:
            ev_tokens = tokenize(ev.get("title", ""))
            overlap = len(cl_tokens & ev_tokens) / max(1, len(cl_tokens | ev_tokens))
            if overlap >= 0.45 and abs(int(cl["date"][:4]) - int(ev["date"][:4])) <= 1:
                is_dup = True
                break
        if not is_dup:
            kept.append(cl)
    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest and cluster real-time US-China geopolitical news")
    parser.add_argument("--live", action="store_true", help="Fetch live GDELT 2.0 + multi-perspective RSS")
    parser.add_argument("--offline-demo", action="store_true", help="Run deterministic offline fixture (CI-safe)")
    parser.add_argument("--lookback-hours", type=int, default=36)
    parser.add_argument("--scenario", type=Path, default=Path("scenarios/us_cn_2022_2026.json"))
    parser.add_argument("--out", type=Path, default=Path("data/news/raw_clusters.json"))
    args = parser.parse_args()

    live = bool(args.live and not args.offline_demo)
    articles: list[dict[str, Any]] = []
    fetch_errors: list[str] = []

    if live:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=args.lookback_hours)
        try:
            gdelt = fetch_gdelt_articles(lookback_hours=args.lookback_hours)
            articles.extend([a for a in gdelt if is_relevant_article(a)])
        except Exception as exc:
            fetch_errors.append(f"GDELT: {exc}")
        for feed in RSS_FEEDS:
            try:
                articles.extend(fetch_rss_articles(feed, cutoff))
            except Exception as exc:
                fetch_errors.append(f"RSS({feed['id']}): {exc}")
    else:
        articles = list(OFFLINE_ARTICLES)

    # Deduplicate identical URLs before clustering
    seen_urls: set[str] = set()
    unique_articles: list[dict[str, Any]] = []
    for a in articles:
        u = a.get("url") or a["title"]
        if u in seen_urls:
            continue
        seen_urls.add(u)
        unique_articles.append(a)

    clusters = cluster_articles(unique_articles)
    deduped = deduplicate_against_scenario(clusters, args.scenario)

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "mode": "live" if live else "offline-fixture",
        "lookbackHours": args.lookback_hours,
        "articleCount": len(unique_articles),
        "clusterCount": len(deduped),
        "fetchErrors": fetch_errors,
        "clusters": deduped,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[INGEST] mode={payload['mode']} articles={payload['articleCount']} "
        f"clusters={payload['clusterCount']} -> {args.out}"
    )
    if fetch_errors:
        print(f"[WARN] Non-fatal feed errors: {'; '.join(fetch_errors)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
