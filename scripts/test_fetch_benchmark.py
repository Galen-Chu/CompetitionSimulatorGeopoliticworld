"""Tests for benchmark data parsing. Run: npm run test:data"""

from __future__ import annotations

import json
import unittest

from fetch_benchmark import make_indicator, parse_owid, parse_world_bank, rd_spending


class FetchBenchmark(unittest.TestCase):
    def test_world_bank_skips_missing_values(self) -> None:
        rows = [
            {"countryiso3code": "USA", "date": "2022", "value": 4},
            {"countryiso3code": "CHN", "date": "2022", "value": 2},
            {"countryiso3code": "CHN", "date": "2023", "value": None},
        ]
        self.assertEqual(parse_world_bank(json.dumps([{}, rows])), {"USA": {"2022": 4.0}, "CHN": {"2022": 2.0}})

    def test_world_bank_error_is_not_silent(self) -> None:
        with self.assertRaises(ValueError):
            parse_world_bank('[{"message":[{"value":"The indicator was not found."}]}]')

    def test_owid_filters_country_year_and_blanks(self) -> None:
        body = "iso_code,year,x\nUSA,2016,1\nUSA,2022,5\nCHN,2022,7\nCHN,2023,\nFRA,2022,9\n"
        self.assertEqual(parse_owid(body, "x"), {"USA": {"2022": 5.0}, "CHN": {"2022": 7.0}})

    def test_rd_spending_is_share_of_gdp(self) -> None:
        gdp = {"USA": {"2022": 1000.0}, "CHN": {"2022": 2000.0}}
        share = {"USA": {"2022": 3.0, "2023": 3.0}, "CHN": {"2022": 2.0}}
        self.assertEqual(rd_spending(share, gdp), {"USA": {"2022": 30.0}, "CHN": {"2022": 40.0}})

    def test_indicator_keeps_shared_years_and_needs_every_trend_year(self) -> None:
        shared = {str(y): 1.0 for y in range(2017, 2024)}
        series = {"USA": {**shared, "2024": 3.0}, "CHN": dict(shared)}
        self.assertEqual(list(make_indicator(series, id="x")["valuesA"]), list(shared))
        for year in ("2019", "2022", "2023"):
            gap = {y: v for y, v in shared.items() if y != year}
            with self.assertRaisesRegex(ValueError, year):
                make_indicator({"USA": shared, "CHN": gap}, id="x")


if __name__ == "__main__":
    unittest.main()
