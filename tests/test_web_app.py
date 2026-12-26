import unittest
from datetime import date

from Options_Pricing import Option
from web_app import STOCKS, SYMBOLS, scenario


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.today = date(2026, 1, 1)
        self.fields = {
            "spot": "107", "strike": "112", "expiry": "2027-01-01",
            "rate": "5", "volatility": "20", "kind": "put", "style": "european",
        }

    def test_spot_matches_chart_and_expiry_payoff(self):
        result = scenario(self.fields, self.today)
        expected = Option(107, 112, 1, 0.05, "put").price(0.20)
        self.assertEqual(result["days"], 365)
        self.assertAlmostEqual(result["price"], expected)
        self.assertAlmostEqual(result["intrinsic"], 5)
        spot_point = next(point for point in result["curve"] if point[0] == 107)
        self.assertEqual(spot_point, [107, result["price"], 5])

    def test_same_day_expiration_and_past_expiry(self):
        result = scenario({**self.fields, "expiry": "2026-01-01"}, self.today)
        self.assertEqual(result["days"], 0)
        self.assertEqual(result["price"], 5)
        self.assertIsNone(result["greeks"])
        self.assertTrue(all(value == payoff for _, value, payoff in result["curve"]))
        with self.assertRaisesRegex(ValueError, "Expiry must be today or later"):
            scenario({**self.fields, "expiry": "2025-12-31"}, self.today)

    def test_invalid_quote_still_returns_pricing_and_curve(self):
        result = scenario({**self.fields, "quote": "999"}, self.today)
        self.assertGreater(result["price"], 0)
        self.assertTrue(result["curve"])
        self.assertIsNone(result["implied"])
        self.assertIsNotNone(result["quote_error"])

    def test_stock_snapshot_has_unique_symbols_and_positive_prices(self):
        self.assertEqual(len(SYMBOLS), len(STOCKS["stocks"]))
        self.assertTrue({"AAPL", "GOOG", "GOOGL", "BRK.B"} <= SYMBOLS)
        self.assertTrue(all(stock["price"] > 0 for stock in STOCKS["stocks"]))
