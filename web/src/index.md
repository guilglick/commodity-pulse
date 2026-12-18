---
title: Overview
---

```js
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, VESSEL_HINT, palette, tonnes, delta, swatch, legend, rows} from "./components/theme.js";
import {stackedArea, versusLastYear, sparkline} from "./components/charts.js";

const kpis = FileAttachment("data/kpis.json").json();
const franceTable = FileAttachment("data/france_daily.parquet").parquet();
```

```js
const pal = palette(dark);
// Charts stop at the last settled day: the newest days are still being filled in by PortWatch
const latest = new Date(kpis.window_end);
const france = rows(franceTable).filter((d) => d.date <= latest);
const k = kpis.last7;
// Tile sparklines: the last 90 settled days of each 7-day average
const sparkStart = d3.utcDay.offset(latest, -90);
const spark = (v) => france.filter((d) => d.vessel_type === v && d.date >= sparkStart && d.avg7 != null).map((d) => ({date: d.date, value: d.avg7}));
```

<p class="eyebrow">Overview · all cargo</p>

# France seaborne imports

<p class="subtitle">Daily cargo unloaded at ${kpis.ports_tracked} French ports, estimated from vessel movements (AIS). Data through <b>${d3.utcFormat("%d %B %Y")(new Date(kpis.latest_date))}</b> · ${kpis.lag_days}-day publication lag.</p>

<div class="hero">
  <span class="value">${tonnes(k.total.tonnes)}</span>
  <span class="label">imported in the 7 days to ${d3.utcFormat("%d %b")(new Date(kpis.window_end))}</span>
  ${delta(k.total.wow_pct, "vs previous week")}
  ${delta(k.total.yoy_pct, "vs same week last year")}
</div>

<div class="grid grid-cols-4">
${VESSELS.map((v) => html`<div class="card tile">
  <div class="label">${swatch(pal.vessel[v])}${VESSEL_LABEL[v]}</div>
  <div class="value">${tonnes(k[v].tonnes)}</div>
  ${delta(k[v].yoy_pct, "YoY")}
  <div class="spark">${resize((width) => sparkline(spark(v), {color: pal.vessel[v], width}))}</div>
  <div class="hint">${VESSEL_HINT[v]}</div>
</div>`)}
</div>

<p class="muted" style="font-size:12px">Headline figures leave out the ${kpis.provisional_days} newest days, which PortWatch is still filling in. Year-on-year compares with the same 7 days 52 weeks earlier (weekday-aligned). Ro-ro ferries are left out (PortWatch misses most ferry freight); the totals still include their 0.5% of tonnes.</p>

```js
const periodInput = Inputs.radio(["3 months", "1 year", "3 years", "All"], {label: "Period", value: "1 year"});
const smoothInput = Inputs.radio(["7-day", "28-day"], {label: "Smoothing", value: "28-day"});
const focusInput = Inputs.select(["total", ...VESSELS], {label: "Year-on-year focus", value: "total", format: (v) => VESSEL_LABEL[v]});
display(html`<div class="filters">${periodInput}${smoothInput}${focusInput}</div>`);
const period = Generators.input(periodInput);
const smooth = Generators.input(smoothInput);
const focus = Generators.input(focusInput);
```

```js
const days = {"3 months": 91, "1 year": 365, "3 years": 3 * 365, All: Infinity}[period];
const start = days === Infinity ? d3.min(france, (d) => d.date) : d3.utcDay.offset(latest, -days);
const avgCol = smooth === "7-day" ? "avg7" : "avg28";
const stacked = france
  .filter((d) => VESSELS.includes(d.vessel_type) && d.date >= start && d[avgCol] != null)
  .map((d) => ({date: d.date, vessel_type: d.vessel_type, value: d[avgCol]}));
```

<div class="card">
  <h2>Daily imports by vessel type</h2>
  <h3>${smooth} rolling average, tonnes per day</h3>
  ${legend(VESSELS, pal.vessel)}
  ${resize((width) => stackedArea(stacked, {pal, width}))}
</div>

```js
// Year-on-year: the 28-day average against the same date 52 weeks earlier
const series = france.filter((d) => d.vessel_type === focus && d.avg28 != null);
const byTime = new Map(series.map((d) => [+d.date, d.avg28]));
const yoy = series
  .filter((d) => d.date >= start)
  .map((d) => ({date: d.date, current: d.avg28, lastYear: byTime.get(+d3.utcDay.offset(d.date, -364))}))
  .filter((d) => d.lastYear != null);
const focusColor = focus === "total" ? pal.ink : pal.vessel[focus];
```

<div class="card">
  <h2>${VESSEL_LABEL[focus]}: this year vs the year before</h2>
  <h3>28-day rolling average, compared with the same weekday 52 weeks earlier</h3>
  ${resize((width) => versusLastYear(yoy, {pal, color: focusColor, width}))}
</div>

```js
// Table view: weekly totals for the selected period (makes every charted value reachable without hover)
const weekly = d3.rollups(
  france.filter((d) => d.date >= start && VESSELS.includes(d.vessel_type)),
  (v) => d3.sum(v, (d) => d.tonnes),
  (d) => +d3.utcMonday.floor(d.date),
  (d) => d.vessel_type
).map(([w, vs]) => ({week: new Date(w), ...Object.fromEntries(vs)}))
 .sort((a, b) => b.week - a.week);
```

<details>
  <summary>Weekly totals table</summary>
  ${Inputs.table(weekly, {
    columns: ["week", ...VESSELS],
    header: {week: "Week of", ...VESSEL_LABEL},
    format: {week: d3.utcFormat("%d %b %Y"), ...Object.fromEntries(VESSELS.map((v) => [v, tonnes]))},
    rows: 12
  })}
</details>
