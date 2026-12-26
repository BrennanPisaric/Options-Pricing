"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("contract");
const ticker = byId("ticker");
const spot = byId("spot");
const expiry = byId("expiry");
const refreshQuote = byId("refresh-quote");
const spotSource = byId("spot-source");
const canvas = byId("price-chart");
const context = canvas.getContext("2d");
const status = byId("scenario-status");
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const axisMoney = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 2, minimumFractionDigits: 0,
});
const dateFormat = new Intl.DateTimeFormat("en-US", {
  month: "short", day: "numeric", year: "numeric", timeZone: "UTC",
});
const greekNames = ["delta", "gamma", "theta", "vega", "rho"];
const stocks = new Map();

let snapshotDate;
let scenario;
let selectedIndex = 0;
let chartBounds;
let pendingTimer;
let scenarioRequest;
let quoteRequest;

async function getJson(url, signal) {
  const response = await fetch(url, { signal });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

function showStatus(message) {
  status.textContent = message;
  status.hidden = !message;
}

function setReadout(point) {
  byId("chart-spot").textContent = point ? money.format(point[0]) : "—";
  byId("chart-model").textContent = point ? money.format(point[1]) : "—";
  byId("chart-payoff").textContent = point ? money.format(point[2]) : "—";
}

function showScenario(result) {
  scenario = result;
  byId("model-price").textContent = result ? money.format(result.price) : "—";
  byId("intrinsic").textContent = result ? money.format(result.intrinsic) : "—";
  byId("days").textContent = result ? result.days : "—";
  byId("implied").textContent = result?.implied != null ? (result.implied * 100).toFixed(2) + "%" : "—";
  byId("implied-note").textContent = result?.quote_error || (
    result?.implied != null ? "From your option quote" : "Requires an option quote"
  );
  for (const greek of greekNames) {
    const value = result?.greeks?.[greek];
    byId(greek).textContent = value == null ? "—" : value.toFixed(4);
  }
  byId("greek-note").textContent = result && !result.greeks
    ? "Requires positive time and volatility"
    : "At current spot and input volatility";
  selectedIndex = result ? result.curve.findIndex(([value]) => value === result.spot) : 0;
  setReadout(result?.curve[selectedIndex]);
  drawChart();
}

function queueScenario() {
  clearTimeout(pendingTimer);
  scenarioRequest?.abort();
  const invalid = Array.from(form.elements).find((field) => field.validity && !field.validity.valid);
  if (invalid) {
    showScenario(null);
    showStatus(invalid === expiry ? "Choose a valid expiration date." : "Check the contract inputs.");
    return;
  }
  showStatus("Calculating…");
  pendingTimer = setTimeout(async () => {
    const request = new AbortController();
    scenarioRequest = request;
    const values = new FormData(form);
    byId("model-name").textContent = values.get("style") === "american"
      ? "American binomial tree" : "European Black–Scholes";
    try {
      const result = await getJson("/api/scenario?" + new URLSearchParams(values), request.signal);
      if (request.signal.aborted) return;
      showStatus("");
      showScenario(result);
    } catch (error) {
      if (request.signal.aborted) return;
      showScenario(null);
      showStatus(error.message);
    }
  }, 125);
}

function drawChart() {
  const { width, height } = canvas.getBoundingClientRect();
  if (!width || !height) return;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  if (!scenario) {
    chartBounds = null;
    return;
  }

  const { curve } = scenario;
  const minimum = curve[0][0];
  const maximum = curve.at(-1)[0];
  const highest = Math.max(0.01, ...curve.map(([, value, payoff]) => Math.max(value, payoff)));
  const power = 10 ** Math.floor(Math.log10(highest / 4));
  const tick = ([1, 2, 2.5, 5, 10].find((value) => value * power >= highest / 4) || 10) * power;
  const ceiling = Math.ceil(highest / tick + 0.1) * tick;
  context.font = "11px system-ui";
  const left = Math.max(49, context.measureText(axisMoney.format(ceiling)).width + 13);
  const right = width - 23;
  const top = 25;
  const bottom = height - 43;
  if (right <= left || bottom <= top) return;
  chartBounds = { left, right, minimum, maximum };
  const x = (value) => left + (value - minimum) / (maximum - minimum) * (right - left);
  const y = (value) => bottom - value / ceiling * (bottom - top);

  context.fillStyle = "#51677c";
  context.textAlign = "left";
  context.fillText("Value per share", left, 14);
  context.textAlign = "right";
  for (let index = 0; index <= Math.round(ceiling / tick); index++) {
    const value = index * tick;
    context.strokeStyle = index === 0 ? "#c8d5e2" : "#e6edf4";
    context.lineWidth = 1;
    context.beginPath();
    context.moveTo(left, y(value));
    context.lineTo(right, y(value));
    context.stroke();
    context.fillText(axisMoney.format(value), left - 8, y(value) + 4);
  }
  context.textAlign = "center";
  const intervals = width < 410 ? 3 : 5;
  for (let index = 0; index <= intervals; index++) {
    const value = minimum + (maximum - minimum) * index / intervals;
    context.textAlign = index === 0 ? "left" : index === intervals ? "right" : "center";
    context.fillText(axisMoney.format(value), x(value), bottom + 16);
  }
  context.textAlign = "center";
  context.fillText("Stock price", (left + right) / 2, height - 8);

  const fill = context.createLinearGradient(0, top, 0, bottom);
  fill.addColorStop(0, "#cfe2ff");
  fill.addColorStop(1, "#f3f8ff");
  context.beginPath();
  context.moveTo(left, bottom);
  for (const [stock, value] of curve) context.lineTo(x(stock), y(value));
  context.lineTo(right, bottom);
  context.closePath();
  context.fillStyle = fill;
  context.fill();

  function strokeCurve(column, color, dash, lineWidth) {
    context.beginPath();
    for (const point of curve) context.lineTo(x(point[0]), y(point[column]));
    context.strokeStyle = color;
    context.lineWidth = lineWidth;
    context.setLineDash(dash);
    context.stroke();
    context.setLineDash([]);
  }

  strokeCurve(1, "#246be0", [], 2.5);
  strokeCurve(2, "#646e86", [5, 5], 1.5);
  const point = curve[selectedIndex];
  const marker = x(point[0]);
  context.strokeStyle = "#8198b3";
  context.lineWidth = 1;
  context.setLineDash([3, 4]);
  context.beginPath();
  context.moveTo(marker, top);
  context.lineTo(marker, bottom);
  context.stroke();
  context.setLineDash([]);
  context.beginPath();
  context.arc(marker, y(point[1]), 4.5, 0, 2 * Math.PI);
  context.lineWidth = 2;
  context.strokeStyle = "#ffffff";
  context.fillStyle = "#246be0";
  context.fill();
  context.stroke();
}

function selectPoint(index) {
  if (selectedIndex === index) return;
  selectedIndex = index;
  setReadout(scenario.curve[index]);
  drawChart();
}

canvas.addEventListener("pointermove", (event) => {
  if (!scenario || !chartBounds) return;
  const { left, right, minimum, maximum } = chartBounds;
  const offset = event.clientX - canvas.getBoundingClientRect().left;
  const stock = minimum + (offset - left) / (right - left) * (maximum - minimum);
  const nearest = scenario.curve.reduce((best, point, index, points) => (
    Math.abs(point[0] - stock) < Math.abs(points[best][0] - stock) ? index : best
  ), 0);
  selectPoint(nearest);
});
canvas.addEventListener("pointerleave", () => {
  if (scenario) selectPoint(scenario.curve.findIndex(([value]) => value === scenario.spot));
});
canvas.addEventListener("keydown", (event) => {
  if (!scenario || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
  event.preventDefault();
  const step = event.key === "ArrowLeft" ? -1 : 1;
  selectPoint(Math.max(0, Math.min(scenario.curve.length - 1, selectedIndex + step)));
});
new ResizeObserver(drawChart).observe(canvas);

function formatDate(value) {
  return dateFormat.format(new Date(value + "T00:00:00Z"));
}

function setTicker() {
  quoteRequest?.abort();
  const stock = stocks.get(ticker.value);
  refreshQuote.disabled = !stock;
  if (stock) {
    spot.value = stock.price;
    spotSource.textContent = "Reference price · " + formatDate(snapshotDate);
  } else {
    spotSource.textContent = "Manual spot price";
  }
  queueScenario();
}

ticker.addEventListener("change", setTicker);
form.addEventListener("input", (event) => {
  if (event.target === ticker) return;
  if (event.target === spot) {
    quoteRequest?.abort();
    refreshQuote.disabled = !ticker.value;
    spotSource.textContent = "Manual spot price";
  }
  queueScenario();
});
form.addEventListener("submit", (event) => event.preventDefault());
form.addEventListener("reset", () => setTimeout(setTicker, 0));

refreshQuote.addEventListener("click", async () => {
  const request = new AbortController();
  quoteRequest = request;
  refreshQuote.disabled = true;
  spotSource.textContent = "Fetching the latest daily price…";
  try {
    const quote = await getJson("/api/quote?" + new URLSearchParams({ symbol: ticker.value }), request.signal);
    if (request.signal.aborted) return;
    spot.value = Number(quote.price.toFixed(2));
    spotSource.textContent = "Yahoo Finance · " + formatDate(quote.as_of);
    queueScenario();
  } catch (error) {
    if (!request.signal.aborted) spotSource.textContent = error.message;
  } finally {
    if (!request.signal.aborted) refreshQuote.disabled = false;
  }
});

async function initialize() {
  try {
    const data = await getJson("/api/stocks");
    snapshotDate = data.as_of;
    expiry.min = data.today;
    expiry.defaultValue = data.default_expiry;
    expiry.value = data.default_expiry;
    const options = document.createDocumentFragment();
    for (const stock of data.stocks) {
      stocks.set(stock.symbol, stock);
      options.append(new Option(stock.symbol + " — " + stock.name, stock.symbol));
    }
    byId("stocks").append(options);
    queueScenario();
  } catch (error) {
    showStatus("Could not load the dashboard. Check that the local server is running.");
  }
}

initialize();
