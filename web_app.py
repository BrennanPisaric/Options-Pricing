"""Serve the options pricing dashboard on the local machine."""

import argparse
import json
from dataclasses import asdict, replace
from datetime import date, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import isfinite
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from Options_Pricing import Option

WEB_DIR = Path(__file__).resolve().parent / "web"
STOCKS = json.loads((WEB_DIR / "sp100.json").read_text(encoding="utf-8"))
SYMBOLS = {stock["symbol"] for stock in STOCKS["stocks"]}
ASSETS = {
    "/": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
}


def scenario(fields, today):
    expiry = date.fromisoformat(fields["expiry"])
    days = (expiry - today).days
    if days < 0:
        raise ValueError("Expiry must be today or later.")
    option = Option(
        spot=float(fields["spot"]),
        strike=float(fields["strike"]),
        time=days / 365,
        rate=float(fields["rate"]) / 100,
        kind=fields["kind"],
        style=fields["style"],
    )
    volatility = float(fields["volatility"]) / 100
    price = option.price(volatility)
    greeks = asdict(option.greeks(volatility)) if days and volatility else None
    implied = None
    quote_error = None
    if fields.get("quote"):
        try:
            implied = option.implied_volatility(float(fields["quote"]))
        except ValueError as error:
            quote_error = str(error)

    low = min(option.spot, option.strike) * 0.75
    high = max(option.spot, option.strike) * 1.25
    spots = {option.spot, option.strike}
    spots.update(low + (high - low) * index / 40 for index in range(41))
    sign = 1 if option.kind == "call" else -1
    return {
        "price": price,
        "intrinsic": max(sign * (option.spot - option.strike), 0),
        "spot": option.spot,
        "strike": option.strike,
        "days": days,
        "greeks": greeks,
        "implied": implied,
        "quote_error": quote_error,
        "curve": [
            [spot, replace(option, spot=spot).price(volatility),
             max(sign * (spot - option.strike), 0)]
            for spot in sorted(spots)
        ],
    }


def latest_quote(symbol):
    import yfinance

    history = yfinance.Ticker(symbol.replace(".", "-")).history(
        period="5d", auto_adjust=False, timeout=5, raise_errors=True,
    )
    prices = history["Close"].dropna()
    close = float(prices.iloc[-1])
    if not isfinite(close) or close <= 0:
        raise ValueError("No usable daily price.")
    return {"symbol": symbol, "price": close, "as_of": prices.index[-1].date().isoformat()}


class DashboardHandler(BaseHTTPRequestHandler):
    def send_data(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # A newer form edit can cancel an in-flight scenario request.
            pass

    def send_json(self, status, value):
        self.send_data(status, "application/json", json.dumps(value, allow_nan=False).encode())

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ASSETS:
            name, content_type = ASSETS[url.path]
            self.send_data(HTTPStatus.OK, content_type, (WEB_DIR / name).read_bytes())
        elif url.path == "/api/stocks":
            today = date.today()
            self.send_json(HTTPStatus.OK, {
                **STOCKS,
                "today": today.isoformat(),
                "default_expiry": (today + timedelta(days=365)).isoformat(),
            })
        elif url.path in ("/api/scenario", "/api/quote"):
            fields = {key: values[-1] for key, values in parse_qs(url.query).items()}
            if url.path == "/api/scenario":
                self.serve_scenario(fields)
            else:
                self.serve_quote(fields.get("symbol"))
        else:
            self.send_json(HTTPStatus.NOT_FOUND, {"error": "Page not found."})

    def serve_scenario(self, fields):
        try:
            self.send_json(HTTPStatus.OK, scenario(fields, date.today()))
        except KeyError:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Complete the contract inputs."})
        except (ValueError, OverflowError, ZeroDivisionError) as error:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(error)})

    def serve_quote(self, symbol):
        if symbol not in SYMBOLS:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Choose an S&P 100 ticker."})
            return
        try:
            quote = latest_quote(symbol)
        except ImportError:
            self.send_json(HTTPStatus.SERVICE_UNAVAILABLE, {
                "error": "Install requirements.txt to refresh prices from Yahoo Finance.",
            })
        except Exception:
            self.send_json(HTTPStatus.BAD_GATEWAY, {
                "error": "Yahoo Finance did not return a daily price. You can still edit spot.",
            })
        else:
            self.send_json(HTTPStatus.OK, quote)

    def log_message(self, format, *args):
        # Form edits generate repeated successful requests.
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler) as server:
        print(f"Options dashboard at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
