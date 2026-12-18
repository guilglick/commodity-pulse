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

<p class="eyebrow">Ports map · 28-day window</p>

# Where the cargo lands

<p class="subtitle">Average daily imports per port over the 28 days ending on the chosen date. Press play to watch the last year week by week, or click a port to open its detail page.</p>

```js
const weeks = Math.floor((latest - asDate(lo)) / (7 * 864e5)) - 4;
const offsetInput = Inputs.range([-weeks, 0], {step: 1, value: 0, label: "Weeks back"});
// Play: step the slider from 52 weeks back to the latest week
const PLAY = "▶ Play last year";
const playButton = html`<button class="play">${PLAY}</button>`;
let timer = null;
function setOffset(v) {
  offsetInput.value = v;
  offsetInput.dispatchEvent(new Event("input", {bubbles: true}));
}
function stop() {
  clearInterval(timer);
  timer = null;
  playButton.textContent = PLAY;
}
playButton.onclick = () => {
  if (timer) return stop();
  let v = Math.max(-52, -weeks);
  setOffset(v);
  playButton.textContent = "❚❚ Pause";
  timer = setInterval(() => (++v >= 0 ? (setOffset(0), stop()) : setOffset(v)), 650);
};
invalidation.then(stop);
display(html`<div class="filters">${offsetInput}${playButton}</div>`);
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
<div class="card grid-colspan-2 map-card">
  <div class="map-head">
    <div>
      <div class="map-value">${tonnes(totalFrance)}<span> / day</span></div>
      <div class="muted">across France, 28 days to <b>${d3.utcFormat("%d %b %Y")(end)}</b></div>
    </div>
  </div>
  ${legend(MAP_KEYS, mapColors, {...VESSEL_LABEL, other: "Other / none"})}
  ${resize((width) => portMap(width))}
  <p class="muted" style="font-size:12px;margin:0">Bubble area ∝ average daily imports · colour = dominant vessel type</p>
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
  const height = Math.min(700, Math.max(420, width * 0.92));
  const rMax = Math.min(48, width / 16);
  const rScale = d3.scaleSqrt([0, d3.max(window28, (d) => d.total) || 1], [0, rMax]);
  // Label the biggest ports with name and tonnage, skipping any within ~150 km of one already labelled
  const top = [];
  for (const p of d3.sort(window28, (d) => -d.total)) {
    if (top.length === 6 || !(p.total > 0)) break;
    if (top.every((q) => Math.hypot(p.lat - q.lat, p.lon - q.lon) > 1.5)) top.push(p);
  }
  const chart = Plot.plot({
    width,
    height,
    margin: 0,
    projection: {type: "conic-conformal", parallels: [44, 49], rotate: [-3, 0],
      domain: {type: "MultiPoint", coordinates: [[-5.4, 41.2], [9.8, 51.9]]}},
    r: {type: "identity"},
    marks: [
      Plot.sphere({fill: pal.sea, stroke: "none"}),
      Plot.geo(land, {fill: pal.land, stroke: pal.border, strokeWidth: 0.5}),
      Plot.geo(france, {fill: pal.france, stroke: pal.border, strokeWidth: 1}),
      Plot.dot(window28.filter((d) => d.total > 0), {
        x: "lon", y: "lat", r: (d) => Math.max(2.5, rScale(d.total)),
        fill: (d) => mapColors[d.group], fillOpacity: 0.82,
        stroke: "var(--theme-background)", strokeWidth: 1.5, sort: {channel: "r", order: "descending"}
      }),
      // One text mark per label so each sits just above its own bubble
      ...top.map((p) => Plot.text([p], {
        x: "lon", y: "lat", dy: -rScale(p.total) - 10, lineAnchor: "bottom",
        text: (d) => `${d.portname}\n${tonnes(d.total)}/d`, fill: pal.ink, fontSize: 12, fontWeight: 600,
        stroke: pal.france, strokeWidth: 4, paintOrder: "stroke"
      })),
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
  chart.style.borderRadius = "8px";
  chart.addEventListener("click", () => {
    if (chart.value) location.href = `./port?id=${encodeURIComponent(chart.value.portid)}`;
  });
  return chart;
}

function ranking(width) {
  width = Math.max(width, 320); // the card can momentarily measure ~0px on first layout
  const top = d3.sort(window28, (d) => -d.total).slice(0, 18);
  const order = top.map((d) => d.portname);
  const long = top.flatMap((d) => VESSELS.map((v) => ({portname: d.portname, vessel_type: v, value: d[v] ?? 0, total: d.total})));
  return Plot.plot({
    width,
    height: order.length * 32 + 30,
    marginLeft: 130,
    marginRight: 60,
    style: {fontSize: "12px"},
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
