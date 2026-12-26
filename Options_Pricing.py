"""Price vanilla European and American options on non-dividend-paying stocks."""

import argparse
from dataclasses import dataclass, replace
from math import erfc, exp, isfinite, log, log1p, pi, sqrt, tanh


def _normal_cdf(value: float) -> float:
    return 0.5 * erfc(-value / sqrt(2))


@dataclass(frozen=True)
class Greeks:
    """Price sensitivities, with theta per day and vega and rho per point."""

    delta: float
    gamma: float
    theta: float
    vega: float
    rho: float


@dataclass(frozen=True)
class Option:
    """A vanilla option with time in years and a continuously compounded rate."""

    spot: float
    strike: float
    time: float
    rate: float
    kind: str = "call"
    style: str = "european"
    steps: int = 400

    def __post_init__(self) -> None:
        if not all(isfinite(value) for value in (self.spot, self.strike, self.time, self.rate)):
            raise ValueError("Spot, strike, time and rate must be finite.")
        if self.spot <= 0 or self.strike <= 0 or self.time < 0:
            raise ValueError("Spot and strike must be positive and time cannot be negative.")
        if self.kind not in ("call", "put"):
            raise ValueError("Kind must be 'call' or 'put'.")
        if self.style not in ("european", "american"):
            raise ValueError("Style must be 'european' or 'american'.")
        if type(self.steps) is not int or self.steps < 1:
            raise ValueError("Tree steps must be a positive integer.")

    @property
    def _sign(self) -> int:
        return 1 if self.kind == "call" else -1

    def _zero_volatility_price(self) -> float:
        discounted_strike = self.strike * exp(-self.rate * self.time)
        expiry_value = max(self._sign * (self.spot - discounted_strike), 0.0)
        if self.style == "american":
            return max(expiry_value, self._sign * (self.spot - self.strike))
        return expiry_value

    def _d_values(self, volatility: float) -> tuple[float, float]:
        total_volatility = volatility * sqrt(self.time)
        moneyness = log(self.spot) - log(self.strike) + self.rate * self.time
        d1 = moneyness / total_volatility + total_volatility / 2
        return d1, d1 - total_volatility

    def price(self, volatility: float) -> float:
        """Return the theoretical price per share at the given annual volatility."""
        if not isfinite(volatility) or volatility < 0:
            raise ValueError("Volatility must be finite and nonnegative.")
        if self.time == 0 or volatility == 0:
            return self._zero_volatility_price()
        if self.style == "american":
            return self._american_price(volatility)

        d1, d2 = self._d_values(volatility)
        sign = self._sign
        discounted_strike = self.strike * exp(-self.rate * self.time)
        value = sign * (
            self.spot * _normal_cdf(sign * d1)
            - discounted_strike * _normal_cdf(sign * d2)
        )
        return max(value, self._zero_volatility_price())

    def _american_price(self, volatility: float) -> float:
        dt = self.time / self.steps
        jump = 2 * volatility * sqrt(dt)
        # Equal probabilities with an expected stock growth factor of exp(rate * dt).
        log_down = self.rate * dt + log1p(tanh(jump / 2)) - jump
        log_spot = log(self.spot)
        sign = self._sign
        discount = exp(-self.rate * dt)
        expiry_base = log_spot + self.steps * log_down
        values = [
            max(sign * (exp(expiry_base + node * jump) - self.strike), 0.0)
            for node in range(self.steps + 1)
        ]
        for level in range(self.steps - 1, 0, -1):
            base = log_spot + level * log_down
            for node in range(level + 1):
                exercise = sign * (exp(base + node * jump) - self.strike)
                continuation = discount * (values[node] + values[node + 1]) / 2
                values[node] = max(exercise, continuation)
        return max(
            self._zero_volatility_price(),
            discount * (values[0] + values[1]) / 2,
        )

    def greeks(self, volatility: float) -> Greeks:
        """Return delta, gamma, daily theta, and vega and rho per percentage point."""
        if self.time == 0 or not isfinite(volatility) or volatility <= 0:
            raise ValueError("Greeks require positive time and finite positive volatility.")
        if self.style == "american":
            return self._american_greeks(volatility)

        d1, d2 = self._d_values(volatility)
        sign = self._sign
        root_time = sqrt(self.time)
        density = exp(-0.5 * d1**2) / sqrt(2 * pi)
        discounted_strike = self.strike * exp(-self.rate * self.time)
        strike_probability = _normal_cdf(sign * d2)
        return Greeks(
            delta=sign * _normal_cdf(sign * d1),
            gamma=density / (self.spot * volatility * root_time),
            theta=(-self.spot * density * volatility / (2 * root_time)
                   - sign * self.rate * discounted_strike * strike_probability) / 365,
            vega=self.spot * density * root_time / 100,
            rho=sign * self.time * discounted_strike * strike_probability / 100,
        )

    def _american_greeks(self, volatility: float) -> Greeks:
        spot_bump = self.spot * 0.02
        time_bump = min(1 / 365, self.time / 2)
        volatility_bump = min(0.001, volatility / 2)
        rate_bump = 0.0001
        base = self.price(volatility)
        spot_up = replace(self, spot=self.spot + spot_bump).price(volatility)
        spot_down = replace(self, spot=self.spot - spot_bump).price(volatility)
        time_up = replace(self, time=self.time + time_bump).price(volatility)
        time_down = replace(self, time=self.time - time_bump).price(volatility)
        rate_up = replace(self, rate=self.rate + rate_bump).price(volatility)
        rate_down = replace(self, rate=self.rate - rate_bump).price(volatility)
        return Greeks(
            delta=(spot_up - spot_down) / (2 * spot_bump),
            gamma=((spot_up - base) - (base - spot_down)) / spot_bump**2,
            theta=(time_down - time_up) / (2 * time_bump * 365),
            vega=(self.price(volatility + volatility_bump)
                  - self.price(volatility - volatility_bump)) / (2 * volatility_bump * 100),
            rho=(rate_up - rate_down) / (2 * rate_bump * 100),
        )

    def implied_volatility(self, market_price: float) -> float:
        """Fit annual volatility to a quoted per-share price by bisection."""
        if self.time == 0:
            raise ValueError("Implied volatility requires positive time to expiry.")
        lower_price = self._zero_volatility_price()
        if self.kind == "call":
            upper_price = self.spot
        else:
            discount_rate = self.rate if self.style == "european" else min(self.rate, 0)
            upper_price = self.strike * exp(-discount_rate * self.time)
        if not isfinite(market_price) or not lower_price <= market_price < upper_price:
            raise ValueError(
                f"Market price must be at least {lower_price:.8g} and below {upper_price:.8g}."
            )
        if market_price == lower_price:
            if self.style == "american":
                raise ValueError("A quote at the American price floor can imply multiple volatilities.")
            return 0.0

        low, high = 0.0, 0.5
        while self.price(high) < market_price:
            if high == 8.0:
                raise ValueError("No implied volatility found up to 800% annual volatility.")
            high *= 2
        while high - low > 1e-8:
            midpoint = (low + high) / 2
            if self.price(midpoint) < market_price:
                low = midpoint
            else:
                high = midpoint
        return (low + high) / 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spot", type=float, default=100, help="underlying price")
    parser.add_argument("--strike", type=float, default=100, help="strike price")
    parser.add_argument("--time", type=float, default=1, help="years to expiry")
    parser.add_argument("--rate", type=float, default=0.05, help="annual risk-free rate as a decimal")
    parser.add_argument("--volatility", type=float, default=0.20, help="annual volatility as a decimal")
    parser.add_argument("--style", choices=("european", "american", "both"), default="both")
    parser.add_argument("--kind", choices=("call", "put", "both"), default="both")
    parser.add_argument("--steps", type=int, default=400, help="number of American tree steps")
    parser.add_argument("--market-price", type=float, help="quote per share for implied volatility")
    args = parser.parse_args()

    if args.market_price is not None and "both" in (args.style, args.kind):
        parser.error("--market-price requires a single --style and --kind.")
    styles = ("european", "american") if args.style == "both" else (args.style,)
    kinds = ("call", "put") if args.kind == "both" else (args.kind,)

    try:
        for style in styles:
            for kind in kinds:
                option = Option(args.spot, args.strike, args.time, args.rate, kind, style, args.steps)
                price = option.price(args.volatility)
                implied = (
                    option.implied_volatility(args.market_price)
                    if args.market_price is not None else None
                )
                print(f"{style.title()} {kind}: {price:.4f} at {args.volatility:.2%} volatility")
                if args.time > 0 and args.volatility > 0:
                    risk = option.greeks(args.volatility)
                    print(
                        f"  Delta {risk.delta:.4f}  Gamma {risk.gamma:.4f}  "
                        f"Theta/day {risk.theta:.4f}  Vega/point {risk.vega:.4f}  "
                        f"Rho/point {risk.rho:.4f}"
                    )
                if implied is not None:
                    print(f"  Implied volatility at quote {args.market_price:g}: {implied:.2%}")
    except (ValueError, OverflowError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
