---
title: Port detail
sql:
  port_weekly: ./data/port_weekly.parquet
  ports: ./data/ports.parquet
---

```js
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, VESSEL_HINT, COUNTRY, palette, tonnes, delta, swatch, legend, rows} from "./components/theme.js";

const portsTable = sql`SELECT * FROM ports ORDER BY portname`;
```

```js
const pal = palette(dark);
const ports = rows(portsTable, []);
const fromUrl = new URLSearchParams(location.search).get("id");
const initial = ports.find((p) => p.portid === fromUrl) ?? ports.find((p) => p.portname === "Rotterdam");
```

```js
const portInput = Inputs.select(ports, {label: "Port", value: initial, format: (p) => `${p.portname}, ${COUNTRY[p.iso3]}`});
const periodInput = Inputs.radio(["1 year", "3 years", "All"], {label: "Period", value: "1 year"});
display(html`<div class="filters">${portInput}${periodInput}</div>`);
const port = Generators.input(portInput);
const period = Generators.input(periodInput);
```

```js
// One row per 7-day window; the last one ends on the last settled day, as on the overview
const weeks = rows(await sql`SELECT * FROM port_weekly WHERE portid = ${port.portid} ORDER BY week_end`, ["week_end"]);
```

```js
const shown = weeks.slice({"1 year": -52, "3 years": -156, All: 0}[period]);
const last = weeks.at(-1);
const yearAgo = weeks.at(-53).total;
const yoy = yearAgo > 0 ? (last.total / yearAgo - 1) * 100 : null;
const quarter = weeks.slice(-13);
const quarterBy = (v) => d3.sum(quarter, (d) => d[v]);
const mainType = d3.greatest(VESSELS.filter((v) => quarterBy(v) > 0), quarterBy);
const day = d3.utcFormat("%d %b %Y");
```

<p class="eyebrow">Port detail · ${COUNTRY[port.iso3]}</p>

# ${port.portname}

<p class="subtitle">${port.locode ?? "No UN/LOCODE"} · PortWatch id ${port.portid} · weeks of 7 days, the last one ending on <b>${day(last.week_end)}</b></p>

<div class="grid grid-cols-4">
  <div class="card tile">
    <div class="label">Unloaded, last 7 days</div>
    <div class="value">${tonnes(last.total)}</div>
    ${delta(yoy, "YoY")}
  </div>
  <div class="card tile">
    <div class="label">Average week, last 13 weeks</div>
    <div class="value">${tonnes(d3.mean(quarter, (d) => d.total))}</div>
  </div>
  <div class="card tile">
    <div class="label">Main vessel type, last 13 weeks</div>
    <div class="value">${mainType ? html`${swatch(pal.vessel[mainType])} ${VESSEL_LABEL[mainType]}` : "–"}</div>
    <div class="hint">${VESSEL_HINT[mainType] ?? "Nothing unloaded"}</div>
  </div>
  <div class="card tile">
    <div class="label">Port calls, last 7 days</div>
    <div class="value">${d3.format(",")(last.portcalls)}</div>
  </div>
</div>

```js
// Each window as a bar covering its 7 days
const span = {x1: (d) => d3.utcDay.offset(d.week_end, -6), x2: (d) => d3.utcDay.offset(d.week_end, 1)};
// A 1px gap between bars, unless they are so thin that it would hide them
const gap = (width) => (width / shown.length > 4 ? {insetLeft: 0.5, insetRight: 0.5} : {});
const middle = (d) => d3.utcDay.offset(d.week_end, -3);
const long = shown.flatMap((d) => VESSELS.map((v) => ({week_end: d.week_end, vessel_type: v, value: d[v]})).filter((d) => d.value > 0));
```

<div class="card">
  <h2>Weekly imports by vessel type</h2>
  <h3>Tonnes unloaded per week</h3>
  ${legend(VESSELS, pal.vessel)}
  ${resize((width) => Plot.plot({
    width, height: 300, marginLeft: 56,
    color: pal.color,
    y: {grid: true, label: "tonnes / week", tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.rectY(long, {...span, y: "value", fill: "vessel_type", stroke: (d) => pal.line[d.vessel_type], strokeWidth: 0.5, order: VESSELS, ...gap(width)}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.tip(shown, Plot.pointerX({x: middle, y: "total", title: (d) => [
        `Week to ${day(d.week_end)}`,
        `${tonnes(d.total)}  all vessels`,
        ...VESSELS.map((v) => `${tonnes(d[v])}  ${VESSEL_LABEL[v]}`)
      ].join("\n")}))
    ]
  }))}
</div>

<div class="card">
  <h2>Port calls per week</h2>
  <h3>Cargo vessels calling at ${port.portname}</h3>
  ${resize((width) => Plot.plot({
    width, height: 200, marginLeft: 56,
    y: {grid: true, label: "calls / week"},
    x: {label: null},
    marks: [
      Plot.rectY(shown, {...span, y: "portcalls", fill: pal.other, ...gap(width)}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.tip(shown, Plot.pointerX({x: middle, y: "portcalls", title: (d) => `${d.portcalls} calls\nweek to ${day(d.week_end)}`}))
    ]
  }))}
</div>

<details>
  <summary>Weekly data table</summary>
  ${Inputs.table(shown.toReversed(), {
    columns: ["week_end", "total", ...VESSELS, "portcalls"],
    header: {week_end: "Week to", portcalls: "Port calls", ...VESSEL_LABEL},
    format: {week_end: day, ...Object.fromEntries(["total", ...VESSELS].map((c) => [c, tonnes]))},
    select: false
  })}
</details>
