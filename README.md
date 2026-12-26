# Options Pricing

A Python demo for pricing European and American stock options, measuring price
sensitivity with Greeks, and recovering implied volatility from a quoted price.
The pricing demo runs offline using only the Python standard library.

## Interactive dashboard

Start the local server from the repository directory with Python 3.11 or newer.

```bash
python3 web_app.py
```

Open [127.0.0.1:8000](http://127.0.0.1:8000). Use `--port 8001` if port 8000
is in use. Press Ctrl+C in the terminal to stop the server.

1. Choose **Call** or **Put**, then **European** or **American**.
2. Edit **Spot price**, **Strike price**, or **Expiration date**. Volatility
   and the risk-free rate are percentages, such as `20` for 20%. The dashboard
   converts the expiration date into calendar days from today and uses 365 days
   per year.
3. Read the **Model price** at the spot you entered. The solid chart line
   reprices the same contract at other stock prices while keeping the remaining
   inputs fixed. The dashed line shows what the option would pay if it expired
   at each stock price. Hover or focus the chart and use the arrow keys to
   inspect the values.
4. Enter an **Option quote** per share to solve for implied volatility. The
   price and Greeks continue to use the volatility in the contract form.

The **Underlying stock** menu includes 101 securities from the December 24,
2026 iShares S&P 100 ETF equity holdings. Selecting a ticker fills in its
dated reference price. You can edit the spot price afterward and change the
strike independently. The bundled snapshot lets the whole dashboard work
offline. [iShares S&P 100 ETF holdings](https://www.blackrock.com/us/individual/products/239723/ishares-s-p-100-etf#holdings)

To use **Fetch latest**, install the optional dependencies in a virtual
environment with `python -m pip install -r requirements.txt`, then start the
server using that environment. This button requests the latest available
daily price from Yahoo Finance and displays its trading date. The price may be
delayed. [Yahoo Finance history interface](https://ranaroussi.github.io/yfinance/reference/yfinance.price_history.html)

## Command-line demo

Clone the repository, open a terminal in its directory, and run this command
with Python 3.11 or newer. On systems where the executable is named `python3`,
use that in place of `python`.

```bash
python Options_Pricing.py
```

The default example prices one-year $100-strike options on a $100 stock with a
5% annual risk-free rate and 20% annual volatility. Prices are per share.

| Style | Call | Put |
| --- | ---: | ---: |
| European | 10.4506 | 5.5735 |
| American, 400 tree steps | 10.4552 | 6.0938 |

The American put is worth more in this example because the holder can exercise
early. The small difference between the call prices comes from using a finite
tree. In the continuous-time model, a non-dividend-paying stock with a positive
interest rate has the same American and European call price.

The command also prints delta, gamma, theta per calendar day, and vega and rho per
percentage point. See the [model guide](docs/models.md) for a worked example of
each calculation and the meaning of those units.

## Price a contract and fit implied volatility

```bash
python Options_Pricing.py --style american --kind put --spot 100 --strike 100 --time 1 --rate 0.05 --volatility 0.20 --market-price 7.50
```

```text
American put: 6.0938 at 20.00% volatility
  Delta -0.4116  Gamma 0.0230  Theta/day -0.0061  Vega/point 0.3749  Rho/point -0.3020
  Implied volatility at quote 7.5: 23.75%
```

Here the demo prices the put and calculates its Greeks at 20% volatility. It
then solves for the volatility that produces the hypothetical $7.50 quote.
Use that fitted value as the volatility input to get Greeks near the quote.

| Argument | Meaning |
| --- | --- |
| `--spot`, `--strike` | Current stock price and exercise price, both positive |
| `--time` | Years until expiration, such as `30/365` entered as `0.08219` |
| `--rate` | Annual continuously compounded risk-free rate, such as `0.05` for 5% |
| `--volatility` | Annualized volatility, such as `0.20` for 20% |
| `--style`, `--kind` | `european` or `american`, and `call` or `put`. Both default to `both`. |
| `--steps` | Number of time steps for the American tree, default 400 |
| `--market-price` | Optional quoted price per share. Supply a single style and kind. |

## Use from Python

```python
from Options_Pricing import Option

put = Option(spot=100, strike=100, time=1, rate=0.05,
             kind="put", style="american")

print(put.price(0.20))
print(put.greeks(0.20))

implied = put.implied_volatility(7.50)
print(f"Implied volatility: {implied:.2%}")
print(put.greeks(implied))
```

## Run the tests

```bash
python -m unittest discover -s tests -v
```

The offline suite covers reference prices, put–call parity, expiry, American
early exercise, price sensitivities, implied-volatility round trips, and
dashboard scenarios. GitHub Actions runs the same command on pushes and pull
requests.

## Optional stock history

The separate `Tickers.py` helper retrieves and plots historical stock data
from Yahoo Finance. Install its dependencies in a virtual environment with
`python -m pip install -r requirements.txt`. This example requires network
access and uses historical stock prices.

```python
from Tickers import Ticker

history = Ticker.get_data("AAPL", "2024-01-01", "2024-03-01")
if history is not None and "Close" in history.columns:
    print(Ticker.get_last_price(history, "Close"))
    plot = Ticker.plot_data(history, "AAPL", "Close")
    plot.show()
```
