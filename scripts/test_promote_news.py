"""Tests for promoting reviewed news into a scenario. Run: npm run test:data"""

from __future__ import annotations

import json
import unittest

from promote_news import REPO_ROOT, PromotionError, check_valid, parse_dirs, prepare_event, promote

SCENARIO = json.loads((REPO_ROOT / "scenarios/us_cn_2022_2026.json").read_text(encoding="utf-8"))
LAST_DATE = SCENARIO["events"][-1]["date"]
FIRST_FORECAST = min(ev["date"] for br in SCENARIO["branches"] for ev in br["events"])


def candidate(event_id: str = "NEWS_T1", date: str = LAST_DATE, direction: int = 1, title: str = "Zebra quartz harbor accord", url: str = "https://news.test/1") -> dict:
    return {
        "articleUrls": [url, "javascript:alert(1)"],
        "event": {
            "id": event_id, "date": date, "title": f"[自動擷取] {title}", "level": "L2", "category": "military_proxy",
            "regime": "unilateral", "mag": 1.1, "cred": 0.55, "origin": "CHN", "arcs": ["USA"],
            "impacts": [{"dim": "D4", "gamma": 1.0, "dirA": 0, "sigA": 0.5, "dirB": direction, "sigB": 0.6}],
            "proxyShifts": [], "sources": ["Test"],
            "perspectives": {"a": "a", "b": "b", "n": "判定為 L2／方向待人工判定"},
        },
    }


def inbox(**changes: str) -> dict:
    return {"sourceMode": "live", "targetScenarioId": SCENARIO["id"], **changes}


class PromoteNews(unittest.TestCase):
    def test_promotes_event_and_moves_forks(self) -> None:
        before = json.dumps(SCENARIO)
        event = prepare_event(candidate())
        updated, skipped = promote(SCENARIO, inbox(), [event])
        check_valid(updated)
        self.assertEqual(len(updated["events"]), len(SCENARIO["events"]) + 1)
        self.assertEqual(event["title"], "Zebra quartz harbor accord")
        self.assertEqual(event["sourceUrls"], ["https://news.test/1"])
        self.assertEqual({br["forkFromEventId"] for br in updated["branches"]}, {"NEWS_T1"})
        self.assertEqual(skipped, [])
        self.assertEqual(json.dumps(SCENARIO), before)

    def test_fork_stays_when_news_overlaps_the_forecast(self) -> None:
        late = prepare_event(candidate(date="2099-01-01"))
        updated, skipped = promote(SCENARIO, inbox(), [late])
        self.assertEqual(len(skipped), len(SCENARIO["branches"]))
        self.assertEqual(updated["branches"], SCENARIO["branches"])
        self.assertLess(LAST_DATE, FIRST_FORECAST)

    def test_undecided_direction_needs_a_decision(self) -> None:
        with self.assertRaisesRegex(PromotionError, "undecided"):
            prepare_event(candidate(direction=0))
        event = prepare_event(candidate(direction=0), parse_dirs(["D4=-1,1"]), "zero_sum")
        self.assertEqual((event["impacts"][0]["dirA"], event["impacts"][0]["dirB"]), (-1, 1))
        self.assertEqual(event["perspectives"]["n"], "判定為 L2／zero_sum")

    def test_bad_directions_are_refused(self) -> None:
        for spec in ("D4", "D4=1", "D9=0,1", "D4=2,0"):
            with self.subTest(spec=spec), self.assertRaises(PromotionError):
                parse_dirs([spec])
        with self.assertRaisesRegex(PromotionError, "no D1 impact"):
            prepare_event(candidate(), parse_dirs(["D1=0,1"]))

    def test_sample_data_and_wrong_target_are_refused(self) -> None:
        event = prepare_event(candidate())
        for box in (inbox(sourceMode="offline-fixture"), inbox(targetScenarioId="other")):
            with self.subTest(box=box), self.assertRaises(PromotionError):
                promote(SCENARIO, box, [event])

    def test_duplicates_are_refused(self) -> None:
        first = prepare_event(candidate())
        updated, _ = promote(SCENARIO, inbox(), [first])
        other = "Maple violet tundra summit"
        for label, dup in {
            "id": candidate(title=other, url="https://news.test/2"),
            "url": candidate("NEWS_T2", title=other),
            "title": candidate("NEWS_T2", url="https://news.test/2"),
        }.items():
            with self.subTest(label), self.assertRaisesRegex(PromotionError, "already in the timeline"):
                promote(updated, inbox(), [prepare_event(dup)])

    def test_invalid_event_is_refused(self) -> None:
        bad = prepare_event(candidate())
        bad["origin"] = "XXX"
        updated, _ = promote(SCENARIO, inbox(), [bad])
        with self.assertRaisesRegex(PromotionError, "not a valid scenario"):
            check_valid(updated)


if __name__ == "__main__":
    unittest.main()
