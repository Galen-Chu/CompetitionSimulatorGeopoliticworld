#!/usr/bin/env python3
"""Python client demo communicating with scripts/engine_bridge.mjs over JSON-Lines stdio.

Demonstrates how external game engines or Python agents can initialize a scenario,
play Action Point cards against a built-in AI policy, inspect triggers & endings,
and persist session state without duplicating any TypeScript scoring math.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


class EngineBridgeClient:
    def __init__(self, repo_root: Path) -> None:
        self._proc = subprocess.Popen(
            ["node", str(repo_root / "scripts" / "engine_bridge.mjs")],
            cwd=str(repo_root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self._seq = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        assert self._proc.stdin and self._proc.stdout
        self._seq += 1
        req = {"id": self._seq, "method": method, "params": params or {}}
        self._proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
        self._proc.stdin.flush()
        line = self._proc.stdout.readline()
        if not line:
            err = self._proc.stderr.read() if self._proc.stderr else ""
            raise RuntimeError(f"Engine bridge exited unexpectedly: {err}")
        resp = json.loads(line)
        if not resp.get("ok"):
            raise RuntimeError(f"RPC error ({method}): {resp.get('error')}")
        return resp["result"]

    def close(self) -> None:
        if self._proc.stdin:
            self._proc.stdin.close()
        self._proc.wait(timeout=5)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    client = EngineBridgeClient(repo_root)
    try:
        ping = client.call("ping")
        init_res = client.call(
            "init",
            {"scenarioPath": "scenarios/game_mod_template.json", "seed": 2026, "daysPerTurn": 45},
        )
        cards = client.call("list_cards")["cards"]

        turn1 = client.call(
            "play_cards",
            {
                "actor": "A",
                "cards": [
                    {"cardId": "tech_breakthrough"},
                    {"cardId": "proxy_courtship", "targetProxyIso": "JUP"},
                ],
                "aiPolicy": "weakest",
                "victoryConfig": {"maxTurns": 4},
            },
        )
        saved = client.call("save")

        print(f"=== External Engine Bridge Demo ({ping['engine']} v{ping['version']}) ===")
        print(f"Loaded scenario : {init_res['scenarioId']} ({len(cards)} action cards available)")
        step = turn1["step"]
        snap = step["snapshot"]
        outcome = turn1["outcome"]
        print(
            f"Turn {step['turn']} ({step['date']}) : "
            f"A={snap['totalAbsA']:.2f} vs B={snap['totalAbsB']:.2f} "
            f"| AI={turn1['aiAction']['title']}"
        )
        print(f"Fired Triggers  : {step['firedTriggers'] or ['(none)']}")
        print(f"Outcome Status  : {outcome['endingId']} — {outcome['title']}")
        print(f"Saved State Ver : v{saved['version']} (events={len(saved['scenario']['events'])})")
    finally:
        client.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
