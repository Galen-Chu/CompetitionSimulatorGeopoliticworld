#!/usr/bin/env python3
"""Count news candidates that no earlier inbox has already proposed.

An event counts as already proposed when it shares its id or any article URL with
an earlier inbox. Ids alone are not enough: they change when a story gains a new
lead headline or date. Timestamps and scores are ignored.

Usage:
  python3 scripts/count_new_candidates.py NEW.json [EARLIER.json ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def candidate_keys(candidate: dict[str, Any]) -> set[str]:
    keys = {url.split("#")[0].split("?")[0].rstrip("/") for url in candidate.get("articleUrls", []) if url}
    event_id = candidate.get("event", {}).get("id")
    return keys | {event_id} if event_id else keys


def load_candidates(path: str) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text(encoding="utf-8")).get("candidates", [])


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    seen = {key for path in argv[1:] for cand in load_candidates(path) for key in candidate_keys(cand)}
    print(sum(1 for cand in load_candidates(argv[0]) if not candidate_keys(cand) & seen))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
