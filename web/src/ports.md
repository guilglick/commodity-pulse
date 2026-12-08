---
title: Ports map
sql:
  port_daily: ./data/port_daily.parquet
---

```js
import * as d3 from "npm:d3";
import * as topojson from "npm:topojson-client";
import {VESSELS, VESSEL_LABEL, palette, tonnes, legend, rows, asDate} from "./components/theme.js";

const portsTable = FileAttachment("data/ports.parquet").parquet();
const kpis = FileAttachment("data/kpis.json").json();
const world = fetch(import.meta.resolve("npm:world-atlas/countries-50m.json")).then((r) => r.json());
```

```js
const pal = palette(dark);
const ports = new Map(rows(portsTable, []).map((p) => [p.portid, p]));
const [{lo, hi}] = await sql`SELECT min(date) AS lo, max(date) AS hi FROM port_daily`;
// Default to the last settled day (the newest days are still being filled in)
const latest = new Date(kpis.window_end);
const land = topojson.feature(world, world.objects.countries);
const france = land.features.find((f) => f.id === "250");
```

# Where the cargo lands

<p class="subtitle">Average daily imports per port over the 28 days ending on the chosen date. Click a port to open its detail page.</p>

```js
const weeks = Math.floor((latest - asDate(lo)) / (7 * 864e5)) - 4;
const offsetInput = Inputs.range([-weeks, 0], {step: 1, value: 0, label: "Weeks back"});
display(html`<div class="filters">${offsetInput}</div>`);
const offset = Generators.input(offsetInput);
```

```js
const end = d3.utcDay.offset(latest, 7 * offset);
const begin = d3.utcDay.offset(end, -27);
const iso = d3.utcFormat("%Y-%m-%d");
const window28 = Array.from(await sql`
  SELECT portid,
         avg(import)               AS total,
         avg(import_tanker)        AS tanker,
         avg(import_dry_bulk)      AS dry_bulk,
         avg(import_container)     AS container,
         avg(import_general_cargo) AS general_cargo,
         avg(import_roro)          AS roro,
         sum(portcalls)::INT       AS calls
  FROM port_daily
  WHERE date BETWEEN CAST(${iso(begin)} AS DATE) AND CAST(${iso(end)} AS DATE)
  GROUP BY portid`, (r) => ({...r, ...ports.get(r.portid)}));

// Map colour: dominant vessel type, capped at three hues + "Other" (all-pairs CVD limit)
const MAP_KEYS = ["tanker", "dry_bulk", "container", "other"];
const mapColors = {...pal.vessel, other: pal.other};
for (const p of window28) {
  const top = d3.greatest(VESSELS, (v) => p[v] ?? 0);
  p.group = p.total > 0 ? (MAP_KEYS.includes(top) ? top : "other") : "other";
}
const totalFrance = d3.sum(window28, (d) => d.total);
```

<div class="grid grid-cols-3" style="grid-auto-rows: auto">
<div class="card grid-colspan-2">
  <h2>28 days to ${d3.utcFormat("%d %b %Y")(end)}: ${tonnes(totalFrance)} per day across France</h2>
  <h3>Bubble area ∝ average daily imports · colour = dominant vessel type</h3>
  ${legend(MAP_KEYS, mapColors, {...VESSEL_LABEL, other: "Other / none"})}
  ${resize((width) => portMap(width))}
</div>
<div class="card">
  <h2>Top ports</h2>
  <h3>Average tonnes per day, by vessel type</h3>
  ${legend(VESSELS, pal.vessel)}
  ${resize((width) => ranking(width))}
</div>
</div>

```js
function portMap(width) {
  // Label the biggest ports, skipping any within ~60 km of one already labelled (avoids collisions)
  const top = [];
  for (const p of d3.sort(window28, (d) => -d.total)) {
    if (top.length === 6) break;
    if (top.every((q) => Math.hypot(p.lat - q.lat, p.lon - q.lon) > 0.6)) top.push(p);
  }
  const chart = Plot.plot({
    width,
    height: Math.min(640, width * 0.95),
    projection: {type: "conic-conformal", parallels: [44, 49], rotate: [-3, 0],
      domain: {type: "MultiPoint", coordinates: [[-5.2, 41.3], [9.6, 51.2]]}},
    r: {range: [0, 34]},
    marks: [
      Plot.geo(land, {fill: pal.land, stroke: pal.border, strokeWidth: 0.5}),
      Plot.geo(france, {fill: pal.france, stroke: pal.border, strokeWidth: 0.75}),
      Plot.dot(window28, {
        x: "lon", y: "lat", r: "total",
        fill: (d) => mapColors[d.group], fillOpacity: 0.85,
        stroke: "var(--theme-background)", strokeWidth: 2, sort: {channel: "r", order: "descending"}
      }),
      Plot.text(top, {x: "lon", y: "lat", text: "portname", dy: -14, fill: pal.ink, stroke: "var(--theme-background)", strokeWidth: 3, fontWeight: 600}),
      Plot.tip(window28, Plot.pointer({
        x: "lon", y: "lat",
        title: (d) => [
          `${d.portname}${d.locode ? ` (${d.locode})` : ""}`,
          `${tonnes(d.total)} / day  all vessels`,
          ...VESSELS.filter((v) => d[v] > 0).map((v) => `${tonnes(d[v])}  ${VESSEL_LABEL[v]}`),
          `${d.calls} port calls in 28 days`
        ].join("\n")
      }))
    ]
  });
  chart.style.cursor = "pointer";
  chart.addEventListener("click", () => {
    if (chart.value) location.href = `./port?id=${encodeURIComponent(chart.value.portid)}`;
  });
  return chart;
}

function ranking(width) {
  width = Math.max(width, 320); // the card can momentarily measure ~0px on first layout
  const top = d3.sort(window28, (d) => -d.total).slice(0, 12);
  const order = top.map((d) => d.portname);
  const long = top.flatMap((d) => VESSELS.map((v) => ({portname: d.portname, vessel_type: v, value: d[v] ?? 0, total: d.total})));
  return Plot.plot({
    width,
    height: order.length * 30 + 30,
    marginLeft: 120,
    marginRight: 56,
    color: pal.color,
    x: {grid: true, label: null, tickFormat: tonnes, ticks: 3},
    y: {domain: order, label: null},
    marks: [
      Plot.barX(long, Plot.stackX({y: "portname", x: "value", fill: "vessel_type", order: VESSELS, insetTop: 4, insetBottom: 4, stroke: "var(--theme-background)", strokeWidth: 1})),
      Plot.text(top, {y: "portname", x: "total", text: (d) => tonnes(d.total), dx: 6, textAnchor: "start", fill: pal.ink2}),
      Plot.tip(long, Plot.pointer(Plot.stackX({y: "portname", x: "value", z: "vessel_type", order: VESSELS,
        title: (d) => `${tonnes(d.value)} / day  ${VESSEL_LABEL[d.vessel_type]}\n${d.portname}`})))
    ]
  });
}
```

```js
const unusual = Array.from(await sql`
  SELECT portid, portname, date, zscore, avg7, avg28
  FROM port_daily
  WHERE anomaly AND date BETWEEN CAST(${iso(d3.utcDay.offset(end, -6))} AS DATE) AND CAST(${iso(end)} AS DATE)
  QUALIFY row_number() OVER (PARTITION BY portid ORDER BY abs(zscore) DESC) = 1
  ORDER BY abs(zscore) DESC`, (r) => ({...r, date: asDate(r.date), direction: r.zscore > 0 ? "▲ Unusually high" : "▼ Unusually low"}));
```

<div class="card">
  <h2>Unusual weeks</h2>
  <h3>Ports whose 7-day average sits ≥ 2.5 standard deviations from their previous 90 days, in the week to ${d3.utcFormat("%d %b")(end)}</h3>
  ${unusual.length ? Inputs.table(unusual, {
    columns: ["portname", "direction", "avg7", "avg28", "zscore", "date"],
    header: {portname: "Port", direction: "Signal", avg7: "7-day avg", avg28: "28-day avg", zscore: "z-score", date: "Peak day"},
    format: {avg7: tonnes, avg28: tonnes, zscore: d3.format("+.1f"), date: d3.utcFormat("%d %b")},
    select: false
  }) : html`<p class="muted">No unusual activity this week.</p>`}
</div>

<details>
  <summary>All ports table</summary>
  ${Inputs.table(d3.sort(window28, (d) => -d.total), {
    columns: ["portname", "locode", "total", ...VESSELS, "calls"],
    header: {portname: "Port", locode: "LOCODE", total: "All vessels", calls: "Port calls", ...VESSEL_LABEL},
    format: Object.fromEntries(["total", ...VESSELS].map((c) => [c, tonnes])),
    select: false
  })}
</details>
