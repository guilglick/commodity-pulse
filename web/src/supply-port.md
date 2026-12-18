---
title: Port supply
sql:
  supply_port: ./data/supply_port.parquet
---

```js
import * as d3 from "npm:d3";
import {FAMILIES, FAMILY_LABEL, familyPalette, palette, tonnes, swatch, legend, rows, asDate} from "./components/theme.js";
import {stackedArea} from "./components/charts.js";

const ports = FileAttachment("data/supply_ports.json").json();
const kpis = FileAttachment("data/kpis.json").json();
const profilesTable = FileAttachment("data/port_profiles.parquet").parquet();
const annualTable = FileAttachment("data/backtest_annual.parquet").parquet();
```

```js
const pal = palette(dark);
const fam = familyPalette(dark);
const end = new Date(kpis.window_end);
const fromUrl = new URLSearchParams(location.search).get("locode");
const initial = ports.find((p) => p.locode === fromUrl) ?? ports[0];
```

```js
const portInput = Inputs.select(ports, {label: "Port authority", value: initial, format: (p) => p.name});
const periodInput = Inputs.radio(["1 year", "3 years", "All"], {label: "Period", value: "1 year"});
display(html`<div class="filters">${portInput}${periodInput}</div>`);
const port = Generators.input(portInput);
const period = Generators.input(periodInput);
```

```js
// 28-day rolling mean per family, computed in DuckDB (one row per day and family)
const history = Array.from(await sql`
  SELECT date, family, tonnes,
         avg(tonnes) OVER (PARTITION BY family ORDER BY date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW) AS avg28
  FROM supply_port
  WHERE locode = ${port.locode}
  ORDER BY date`, (r) => ({...r, date: asDate(r.date)})).filter((d) => d.date <= end);
const days = {"1 year": 365, "3 years": 3 * 365, All: Infinity}[period];
const start = days === Infinity ? d3.min(history, (d) => d.date) : d3.utcDay.offset(end, -days);
const shown = history.filter((d) => d.date >= start);
const present = FAMILIES.filter((f) => d3.sum(shown, (d) => d.family === f ? d.avg28 : 0) > 0);
const profiles = rows(profilesTable, []).filter((d) => d.locode === port.locode);
const annual = rows(annualTable, []).filter((d) => d.locode === port.locode && d.tonnes_official > 0);
const fmtDay = d3.utcFormat("%d %b %Y");
```

<p class="eyebrow">Energy · port authority</p>

# ${port.name}

<p class="subtitle">${port.locode} · estimated daily arrivals by goods family. PortWatch tonnes per vessel type, split with the port's goods mix from the 3 previous years of port statistics (SDES DiDo).</p>

<div class="card">
  <h2>Supply by goods family</h2>
  <h3>28-day rolling average, tonnes per day</h3>
  ${legend(present, fam.family, FAMILY_LABEL)}
  ${resize((width) => stackedArea(shown.filter((d) => d.avg28 != null).map((d) => ({date: d.date, family: d.family, value: d.avg28})),
      {pal, width, height: 300, keys: FAMILIES, labels: FAMILY_LABEL, color: fam.color, series: "family"}))}
</div>

```js
const VESSEL_TITLE = {tanker: "Tankers", dry_bulk: "Bulk carriers"};
function profileChart(vessel, width) {
  const data = profiles.filter((d) => d.vessel_type === vessel && d.share != null && d.year >= 2015);
  return Plot.plot({
    width, height: 220, marginLeft: 44,
    color: fam.color,
    y: {label: "share of inbound tonnes", tickFormat: d3.format(".0%"), domain: [0, 1]},
    x: {label: null, tickFormat: (y) => String(y), interval: 1},
    marks: [
      Plot.barY(data, Plot.stackY({x: "year", y: "share", fill: "family", order: FAMILIES,
        insetLeft: 1, insetRight: 1, stroke: "var(--theme-background)", strokeWidth: 1})),
      Plot.tip(data, Plot.pointer(Plot.stackY({x: "year", y: "share", z: "family", order: FAMILIES,
        title: (d) => `${d.year} · ${FAMILY_LABEL[d.family]}\n${d3.format(".0%")(d.share)} of tonnes (${tonnes(d.tonnes)})`})))
    ]
  });
}
```

<div class="grid grid-cols-2">
${["tanker", "dry_bulk"].map((v) => html`<div class="card">
  <h2>What ${VESSEL_TITLE[v].toLowerCase()} unload here</h2>
  <h3>Goods mix of inbound tonnes per year (SDES DiDo). Empty years: none arrived</h3>
  ${legend(FAMILIES.filter((f) => profiles.some((d) => d.vessel_type === v && d.family === f && d.share > 0)), fam.family, FAMILY_LABEL)}
  ${resize((width) => profileChart(v, width))}
</div>`)}
</div>

```js
// A log scale cannot show 0 (no estimated tonnes that year): those rows stay in the table only
const annualPlotted = annual.filter((d) => d.ratio > 0);
const [lo, hi] = d3.extent(annualPlotted, (d) => d.ratio);
const LOG_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100].filter((x) => x >= lo / 2 && x <= hi * 2);
const annualFamilies = FAMILIES.filter((f) => annualPlotted.some((d) => d.family === f));
```

<div class="card">
  <h2>Check against annual port statistics</h2>
  <h3>Estimated ÷ official inbound tonnes per year and family. 100% = perfect agreement</h3>
  ${legend(annualFamilies, fam.family, FAMILY_LABEL)}
  ${resize((width) => Plot.plot({
    width, height: 260, marginLeft: 56, marginTop: 16,
    color: fam.color,
    y: {type: "log", axis: null},
    x: {label: null, tickFormat: (y) => String(y), interval: 1},
    marks: [
      // 1-2-5 ticks drawn by hand: Plot's log axis (d3 log tickFormat) blanks the 5s
      Plot.gridY(LOG_TICKS),
      Plot.text(LOG_TICKS, {y: (d) => d, text: d3.format(".0%"), frameAnchor: "left", textAnchor: "end", dx: -6, fill: pal.ink2}),
      Plot.ruleY([1], {stroke: pal.ink2}),
      Plot.lineY(annualPlotted, {x: "year", y: "ratio", stroke: "family", z: "family", strokeWidth: 2}),
      Plot.dot(annualPlotted, {x: "year", y: "ratio", fill: "family", r: 4, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.tip(annualPlotted, Plot.pointer({x: "year", y: "ratio",
        title: (d) => `${d.year} · ${FAMILY_LABEL[d.family]}\n${d3.format(".0%")(d.ratio)}  estimate ÷ official\nEstimate ${tonnes(d.tonnes_est)} · official ${tonnes(d.tonnes_official)}`}))
    ]
  }))}
  <p class="muted" style="font-size:13px">Log scale: 50% and 200% are the same distance from 100%. The goods mix comes from earlier years, so a sharp change shows up late. Example: coal at Nantes-Saint-Nazaire after the Cordemais power plant stopped burning coal.</p>
</div>

<details>
  <summary>Annual check table</summary>
  ${Inputs.table(annual.slice().sort((a, b) => b.year - a.year || FAMILIES.indexOf(a.family) - FAMILIES.indexOf(b.family)), {
    columns: ["year", "family", "tonnes_est", "tonnes_official", "ratio"],
    header: {year: "Year", family: "Family", tonnes_est: "Estimate", tonnes_official: "Official (DiDo)", ratio: "Estimate ÷ official"},
    format: {year: String, family: (f) => FAMILY_LABEL[f], tonnes_est: tonnes, tonnes_official: tonnes, ratio: d3.format(".0%")},
    select: false
  })}
</details>

<details>
  <summary>Goods mix table</summary>
  ${Inputs.table(profiles.filter((d) => d.share != null).slice().sort((a, b) => b.year - a.year), {
    columns: ["year", "vessel_type", "family", "tonnes", "share"],
    header: {year: "Year", vessel_type: "Vessel type", family: "Family", tonnes: "Inbound tonnes", share: "Share"},
    format: {year: String, vessel_type: (v) => VESSEL_TITLE[v], family: (f) => FAMILY_LABEL[f], tonnes, share: d3.format(".0%")},
    select: false
  })}
</details>

<details>
  <summary>Daily supply table</summary>
  ${Inputs.table(shown.slice().reverse(), {
    columns: ["date", "family", "tonnes", "avg28"],
    header: {date: "Date", family: "Family", tonnes: "Tonnes", avg28: "28-day avg"},
    format: {date: fmtDay, family: (f) => FAMILY_LABEL[f], tonnes, avg28: tonnes},
    select: false
  })}
</details>
