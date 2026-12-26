import unittest
from dataclasses import replace
from math import exp

from Options_Pricing import Option


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.call = Option(100, 100, 1, 0.05)
        self.put = replace(self.call, kind="put")
        self.american_put = replace(self.put, style="american")

    def test_black_scholes_prices_and_put_call_parity(self):
        call_price = self.call.price(0.20)
        put_price = self.put.price(0.20)
        self.assertAlmostEqual(call_price, 10.4505835722, places=9)
        self.assertAlmostEqual(put_price, 5.5735260223, places=9)
        self.assertAlmostEqual(call_price - put_price, 100 - 100 * exp(-0.05))

    def test_american_exercise_and_tree_convergence(self):
        american_call = replace(self.call, style="american")
        self.assertAlmostEqual(american_call.price(0.20), self.call.price(0.20), delta=0.01)
        self.assertAlmostEqual(self.american_put.price(0.20), 6.09, delta=0.01)
        self.assertGreater(self.american_put.price(0.20), self.put.price(0.20))
        self.assertAlmostEqual(
            self.american_put.price(0.20), replace(self.american_put, steps=800).price(0.20),
            delta=0.01,
        )
        deep_put = replace(self.american_put, spot=50)
        self.assertEqual(deep_put.price(0.20), 50)

    def test_expiry_and_zero_volatility(self):
        for option in (self.call, self.put, self.american_put):
            with self.subTest(option=option):
                expiring = replace(option, spot=80, time=0)
                self.assertEqual(expiring.price(0.20), 0 if option.kind == "call" else 20)
                with self.assertRaises(ValueError):
                    expiring.greeks(0.20)
                with self.assertRaises(ValueError):
                    expiring.implied_volatility(0)
        self.assertAlmostEqual(self.call.price(0), 100 - 100 * exp(-0.05))
        self.assertEqual(replace(self.american_put, spot=80).price(0), 20)
        self.assertEqual(self.call.implied_volatility(self.call.price(0)), 0)

    def test_european_greeks_and_units(self):
        call = self.call.greeks(0.20)
        put = self.put.greeks(0.20)
        self.assertAlmostEqual(call.delta, 0.636831, places=6)
        self.assertAlmostEqual(put.delta, call.delta - 1)
        self.assertAlmostEqual(call.gamma, 0.018762, places=6)
        self.assertAlmostEqual(call.theta, -0.017573, places=6)
        self.assertAlmostEqual(call.vega, 0.375240, places=6)
        self.assertAlmostEqual(call.rho, 0.532325, places=6)
        self.assertAlmostEqual(put.rho, -0.418905, places=6)

    def test_american_call_greeks_approach_european_greeks(self):
        american = replace(self.call, style="american").greeks(0.20)
        european = self.call.greeks(0.20)
        for name in ("delta", "gamma", "theta", "vega", "rho"):
            with self.subTest(greek=name):
                self.assertAlmostEqual(getattr(american, name), getattr(european, name), delta=0.005)

    def test_implied_volatility_round_trip(self):
        for option in (self.call, self.put, self.american_put, replace(self.call, style="american")):
            with self.subTest(option=option):
                quote = option.price(0.72)
                self.assertAlmostEqual(option.implied_volatility(quote), 0.72, places=7)

    def test_implied_volatility_near_zero_with_negative_rates(self):
        option = Option(100, 100, 1, -0.01, kind="put", style="american")
        quote = option.price(0.01)
        self.assertAlmostEqual(option.implied_volatility(quote), 0.01, places=7)

    def test_invalid_and_unidentifiable_quotes(self):
        for quote in (-1, 100, float("nan")):
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                self.call.implied_volatility(quote)
        with self.assertRaisesRegex(ValueError, "price floor"):
            replace(self.american_put, spot=50).implied_volatility(50)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            replace(self.call, steps=0)
        with self.assertRaises(ValueError):
            replace(self.call, spot=float("nan"))
        with self.assertRaises(ValueError):
            self.call.price(-0.20)
        with self.assertRaises(ValueError):
            self.call.greeks(0)
