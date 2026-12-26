# How the pricing models work

The demo assumes a non-dividend-paying stock, constant annual volatility and
interest rates, and a frictionless market. A call pays
`max(stock price − strike, 0)` when exercised. A put pays
`max(strike − stock price, 0)`. European options allow exercise at expiration.
American options also allow early exercise, which the tree checks at every time
step. Both models return a theoretical value per share.

## European options with Black–Scholes

Let `S` be today's stock price, `K` the strike, `T` years until expiry, `r`
the annual continuously compounded rate, and `σ` annual volatility. In the
model, log stock returns over the remaining time are normally distributed with
volatility `σ√T`. The risk-neutral distribution uses an expected stock growth
rate of `r`, and the expected payoff is discounted at that same rate. Evaluating
that discounted expectation gives these formulas.

```text
d₁ = [ln(S/K) + (r + σ²/2)T] / (σ√T)
d₂ = d₁ − σ√T

Call = S N(d₁) − K exp(−rT) N(d₂)
Put  = K exp(−rT) N(−d₂) − S N(−d₁)
```

`N(x)` is the standard normal cumulative distribution function, the probability
that a standard normal random variable is at most `x`. The discounted strike
`K exp(−rT)` expresses the strike in today's dollars.

For `S = K = 100`, `T = 1`, `r = 0.05`, and `σ = 0.20`, we get
`d₁ = 0.35`, `d₂ = 0.15`, and a discounted strike of about $95.12. That gives
a $10.4506 call and a $5.5735 put. As a cross-check, subtracting the put from the
call gives `S − K exp(−rT)`. This relationship is called *put–call parity*.

The code returns the payoff directly at expiry. At zero volatility the path is
deterministic, so the European price is the payoff at the projected expiry stock
price discounted to today. For an American option in this deterministic case,
the code takes the larger of that value and today's exercise payoff. The
discounted exercise payoff is monotone along the deterministic path, so one of
these endpoints is optimal.

## American options with a binomial tree

1. Divide the remaining time into equal steps of length `Δt = T / steps`.
2. At each step the stock can take an up or down branch, each with a
   risk-neutral probability of ½. Let `a = σ√Δt`. The up and down stock
   multipliers are `exp(rΔt) × (1 + tanh(a))` and
   `exp(rΔt) × (1 − tanh(a))`. Their average is `exp(rΔt)`, so the expected
   stock price grows at the risk-free rate for each step.
3. At expiry, assign each node its exercise payoff. Work backward through
   the tree. At each earlier node, discount the average of its two child values
   by `exp(−rΔt)` to get the continuation value. Use the greater of continuation
   and immediate exercise as the node value.
4. The value at today's stock price is the model price.

For a one-step put with a stock price of $80, a $100 strike, one year left, a 5%
rate, and 20% volatility, the next stock prices are about $100.70 and $67.50.
The expiry payoffs are $0 and $32.50. Discounting their average gives a
continuation value of about $15.46. Exercising today returns $20, so the tree
values the put at $20. Try it with the following command.

```bash
python Options_Pricing.py --style american --kind put --spot 80 --steps 1
```

The tree recombines because an up move followed by a down move reaches the same
stock price as a down move followed by an up move. The backward pass uses
quadratic time and linear memory in the number of steps. A one-step tree makes
the arithmetic easy to follow. Use more steps for pricing and compare results
at several step counts to see how sensitive the approximation is to the grid.

## Greeks

Greeks describe local changes around a particular set of model inputs.
Each estimate changes a single input while holding the others fixed.

| Greek | What it measures | Default European call example |
| --- | --- | --- |
| Delta | Change in option price for a $1 move in the stock | A small stock rise of $1 adds about $0.64 per share. |
| Gamma | Change in delta for a $1 move in the stock | A $1 stock rise raises delta by about 0.019. |
| Theta | Change in option price as one calendar day passes | One day passing lowers the price by about $0.018 per share. |
| Vega | Change in option price for a 1 percentage point rise in annual volatility | Moving from 20% to 21% adds about $0.38 per share. |
| Rho | Change in option price for a 1 percentage point rise in the annual risk-free rate | Moving from 5% to 6% adds about $0.53 per share. |

European Greeks come from differentiating the Black–Scholes formula. American
Greeks come from repricing the tree with small increases and decreases in the
input and measuring the slope between the two prices. Gamma instead measures
curvature using both bumped spot prices and the original price. For example,
American delta is `[price(S + h) − price(S − h)] / (2h)`, with `h` equal to 2%
of spot. The time bump is at most one day, the volatility bump at most 0.1
percentage points, and the rate bump is 0.01 percentage points. The results
are then scaled to the table's units.

These are approximations for small changes. American estimates can vary with
tree step count or change abruptly near levels where immediate exercise
becomes optimal. The demo calculates Greeks only with positive time remaining
and positive volatility.

## Implied volatility

Implied volatility is the annual volatility that makes the model price match a
given option quote with the other inputs held fixed. For the $7.50 American put
quote in the README, 20% gives a model price of about $6.09, so the solver needs
to look at higher volatility. It starts with a range from 0% to 50%, doubles
the upper end if needed, and bisects the range until it is narrower than
`1e-8` in decimal volatility. For this example the fitted annual volatility is
about 23.75%.

The solver checks the quote against the model's price bounds before searching.
For example, a European call must be priced below the current stock price and
at least as high as its zero-volatility value. Quotes at the American price
floor are rejected because early exercise or a flat region of the tree can
make the same price consistent with several volatilities. The search caps
annual volatility at 800% and requires positive time to expiry. For American
options, the estimate can change with the tree step count.

## Further reading

- [Black–Scholes assumptions and European pricing](https://www.mathworks.com/help/finance/blsprice.html)
- [Option sensitivity measures](https://www.mathworks.com/help/finance/greek-neutral-portfolios-of-european-stock-options.html)
- [Binomial pricing and early exercise](https://www.mathworks.com/help/finance/pricing-and-analyzing-equity-derivatives.html)
