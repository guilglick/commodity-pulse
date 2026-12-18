---
title: Port detail
sql:
  port_daily: ./data/port_daily.parquet
---

```js
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, VESSEL_HINT, palette, tonnes, swatch, legend, rows, asDate} from "./components/theme.js";
import {stackedArea} from "./components/charts.js";

const portsTable = FileAttachment("data/ports.parquet").parquet();
```

```js
const pal = palette(dark);
const ports = d3.sort(rows(portsTable, []).filter((p) => p.avg_import > 0), (p) => p.portname);
const fromUrl = new URLSearchParams(location.search).get("id");
const initial = ports.find((p) => p.portid === fromUrl) ?? ports.find((p) => p.portname === "Le Havre") ?? ports[0];
```

```js
const portInput = Inputs.select(ports, {label: "Port", value: initial, format: (p) => p.portname});
const periodInput = Inputs.radio(["1 year", "3 years", "All"], {label: "Period", value: "1 year"});
display(html`<div class="filters">${portInput}${periodInput}</div>`);
const port = Generators.input(portInput);
const period = Generators.input(periodInput);
```

```js
// 28-day rolling means per vessel type computed in DuckDB with a window function
const history = Array.from(await sql`
  SELECT date, import, avg7, avg28, zscore, anomaly, portcalls,
         avg(import_tanker)        OVER w AS tanker,
         avg(import_dry_bulk)      OVER w AS dry_bulk,
         avg(import_container)     OVER w AS container,
         avg(import_general_cargo) OVER w AS general_cargo
  FROM port_daily
  WHERE portid = ${port.portid}
  WINDOW w AS (ORDER BY date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW)
  ORDER BY date`, (r) => ({...r, date: asDate(r.date)}));
const latest = history.at(-1).date;
const days = {"1 year": 365, "3 years": 3 * 365, All: Infinity}[period];
const shown = history.filter((d) => days === Infinity || d.date >= d3.utcDay.offset(latest, -days));
```

<p class="eyebrow">Port detail · PortWatch terminal</p>

# ${port.portname}

<p class="subtitle">${port.locode ?? "No UN/LOCODE"} · PortWatch id ${port.portid} · ${port.lat.toFixed(2)}°N, ${port.lon.toFixed(2)}°E</p>

<div class="grid grid-cols-4">
  <div class="card tile">
    <div class="label">Average imports, last 90 days</div>
    <div class="value">${tonnes(port.avg_import)} / day</div>
  </div>
  <div class="card tile">
    <div class="label">Dominant vessel type</div>
    <div class="value">${port.dominant_type ? html`${swatch(pal.vessel[port.dominant_type])} ${VESSEL_LABEL[port.dominant_type]}` : "–"}</div>
    <div class="hint">${VESSEL_HINT[port.dominant_type] ?? ""}</div>
  </div>
  <div class="card tile">
    <div class="label">Port calls, last 90 days</div>
    <div class="value">${d3.format(",")(port.portcalls_recent ?? 0)}</div>
  </div>
  <div class="card tile">
    <div class="label">Unusual weeks in period</div>
    <div class="value">${d3.sum(d3.pairs(shown), ([a, b]) => b.anomaly && !a.anomaly)}</div>
    <div class="hint">|z| ≥ 2.5 vs previous 90 days</div>
  </div>
</div>

<div class="card">
  <h2>Imports by vessel type</h2>
  <h3>28-day rolling average, tonnes per day</h3>
  ${legend(VESSELS.filter((v) => d3.sum(shown, (d) => d[v]) > 0), pal.vessel)}
  ${resize((width) => stackedArea(shown.flatMap((d) => VESSELS.map((v) => ({date: d.date, vessel_type: v, value: d[v]})))
      .filter((d) => d.value != null), {pal, width, height: 300}))}
</div>

<div class="card">
  <h2>Weekly signal and unusual weeks</h2>
  <h3>7-day average imports; ringed dots mark days flagged as unusual</h3>
  ${resize((width) => Plot.plot({
    width, height: 260, marginLeft: 56,
    y: {grid: true, label: "tonnes / day (7-day avg)", tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.lineY(shown, {x: "date", y: "avg7", stroke: pal.ink2, strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot(shown.filter((d) => d.anomaly), {x: "date", y: "avg7", r: 4, fill: pal.ink, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.ruleX(shown, Plot.pointerX({x: "date", stroke: pal.ink2})),
      Plot.tip(shown, Plot.pointerX({x: "date", y: "avg7",
        title: (d) => `${d3.utcFormat("%a %d %b %Y")(d.date)}\n${tonnes(d.avg7)}  7-day avg\n${tonnes(d.import)}  that day${d.zscore != null ? `\nz = ${d3.format("+.1f")(d.zscore)}` : ""}`}))
    ]
  }))}
</div>

```js
const weeklyCalls = d3.rollups(shown, (v) => d3.sum(v, (d) => d.portcalls ?? 0), (d) => +d3.utcMonday.floor(d.date))
  .map(([w, calls]) => ({week: new Date(w), calls}));
```

<div class="card">
  <h2>Port calls per week</h2>
  <h3>Cargo vessels calling at ${port.portname}</h3>
  ${resize((width) => Plot.plot({
    width, height: 200, marginLeft: 56,
    y: {grid: true, label: "calls / week"},
    x: {label: null},
    marks: [
      Plot.rectY(weeklyCalls, {x1: "week", x2: (d) => d3.utcDay.offset(d.week, 7), y: "calls", fill: pal.other, insetLeft: 1, insetRight: 1, rx: 2}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.tip(weeklyCalls, Plot.pointerX({x: (d) => d3.utcDay.offset(d.week, 3), y: "calls",
        title: (d) => `${d.calls} calls\nweek of ${d3.utcFormat("%d %b %Y")(d.week)}`}))
    ]
  }))}
</div>

<details>
  <summary>Daily data table</summary>
  ${Inputs.table(shown.slice().reverse(), {
    columns: ["date", "import", "avg7", "avg28", "portcalls", "zscore"],
    header: {date: "Date", import: "Imports", avg7: "7-day avg", avg28: "28-day avg", portcalls: "Calls", zscore: "z-score"},
    format: {date: d3.utcFormat("%d %b %Y"), import: tonnes, avg7: tonnes, avg28: tonnes, zscore: d3.format("+.1f")},
    select: false
  })}
</details>
