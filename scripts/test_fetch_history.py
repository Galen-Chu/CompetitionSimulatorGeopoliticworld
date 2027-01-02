"""Tests for historical data parsing. Run: npm run test:data"""

from __future__ import annotations

import unittest

from fetch_history import column, dataset_url, indicator, read_rows


class FetchHistory(unittest.TestCase):
    def test_column_skips_missing_codes(self) -> None:
        rows = read_rows("\ufeffEntity,Year,x\nRussia,1947,5\nRussia,1948,-9\nRussia,1949,0\nRussia,1950,\nJapan,1947,7\n")
        self.assertEqual(column(rows, "Russia", "x"), {1947: 5.0})
        self.assertEqual(column(read_rows("country,year,x\nUSSR,1965,3\n"), "USSR", "x"), {1965: 3.0})

    def test_indicator_needs_both_ends_and_keeps_shared_years(self) -> None:
        a = {1980: 1.0, 1981: 2.0, 1982: 3.0, 1983: 4.0}
        b = {1980: 1.0, 1982: 3.0, 1983: 4.0}
        self.assertEqual(list(indicator(a, b, 1980, 1982, id="x")["valuesB"]), ["1980", "1982"])
        with self.assertRaisesRegex(ValueError, "1979 to 1982"):
            indicator(a, b, 1979, 1982, id="x")
        with self.assertRaises(ValueError):
            indicator(a, {}, 1980, 1982, id="x")

    def test_dataset_url_is_escaped(self) -> None:
        self.assertNotIn(" ", dataset_url("A b! (c)"))


if __name__ == "__main__":
    unittest.main()
