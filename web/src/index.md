---
title: Overview
sql:
  country_daily: ./data/country_daily.parquet
  port_weekly: ./data/port_weekly.parquet
  ports: ./data/ports.parquet
---

```js
import * as d3 from "npm:d3";
import * as topojson from "npm:topojson-client";
import {VESSELS, VESSEL_LABEL, VESSEL_HINT, COUNTRY, palette, tonnes, pct, delta, swatch, legend, rows} from "./components/theme.js";
import {stackedArea, versusLastYear, sparkline, portMap} from "./components/charts.js";

const kpis = FileAttachment("data/kpis.json").json();
const world = fetch(import.meta.resolve("npm:world-atlas/countries-50m.json")).then((r) => r.json());
// "EUR" is the total of all the countries
const europeTable = sql`SELECT date, vessel_type, tonnes, avg7, avg28 FROM country_daily WHERE iso3 = 'EUR' ORDER BY date`;
// Every port over the last settled week, the same 7 days as the headline
const portsTable = sql`
  SELECT * FROM port_weekly JOIN ports USING (portid)
  WHERE week_end = (SELECT max(week_end) FROM port_weekly) ORDER BY total DESC`;
```

```js
const pal = palette(dark);
// Charts stop at the last settled day: the newest days are still being filled in by PortWatch
const latest = new Date(kpis.window_end);
const europe = rows(europeTable).filter((d) => d.date <= latest);
const k = kpis.last7.EUR;
const provisionalDays = d3.utcDay.count(latest, new Date(kpis.latest_date));
// Tile sparklines: the last 90 settled days of each 7-day average
const sparkStart = d3.utcDay.offset(latest, -90);
const spark = (v) => europe.filter((d) => d.vessel_type === v && d.date >= sparkStart && d.avg7 != null).map((d) => ({date: d.date, value: d.avg7}));
```

<p class="eyebrow">Overview · all cargo</p>

# Europe seaborne imports

<p class="subtitle">Daily cargo unloaded at ${ports.length} ports in the 22 EU countries with a coast, estimated from vessel movements (AIS). Data through <b>${d3.utcFormat("%d %B %Y")(new Date(kpis.latest_date))}</b> · ${kpis.lag_days}-day publication lag.</p>

<div class="hero">
  <span class="value">${tonnes(k.total.tonnes)}</span>
  <span class="label">unloaded in the 7 days to ${d3.utcFormat("%d %b")(new Date(kpis.window_end))}</span>
  ${delta(k.total.wow_pct, "vs previous week")}
  ${delta(k.total.yoy_pct, "vs same week last year")}
</div>

```js
// Colour = the vessel type that unloaded most; at most three hues + grey stay distinct for colour-blind readers
const MAP_KEYS = ["tanker", "dry_bulk", "container", "other"];
const mapColors = {...pal.vessel, other: pal.other};
const ports = rows(portsTable, ["week_end"]).map((p) => {
  const top = d3.greatest([...VESSELS, "roro"], (v) => p[v]);
  return {...p, country: COUNTRY[p.iso3], group: MAP_KEYS.includes(top) ? top : "other"};
});
// The Canaries, Madeira and the Azores are too far out to frame without shrinking everything else
const atlantic = ports.filter((p) => p.lon < -12);
const mapped = ports.filter((p) => p.lon >= -12);
const countries = topojson.feature(world, world.objects.countries).features;
```

<div class="card map-card">
  <h2>Where the cargo lands</h2>
  <h3>Tonnes unloaded per port in the 7 days to ${d3.utcFormat("%d %b %Y")(latest)}</h3>
  <div class="map-frame">
    ${legend(MAP_KEYS, mapColors, {...VESSEL_LABEL, other: "Other"})}
    ${resize((width) => portMap(mapped, {pal, colors: mapColors, countries, width}))}
  </div>
  <p class="muted">Bubble area shows tonnes; colour shows the vessel type that unloaded the most. Not on the map: ${atlantic.length} ports in the Canaries, Madeira and the Azores (${tonnes(d3.sum(atlantic, (p) => p.total))}).</p>
  <details>
    <summary>All ports table</summary>
    ${Inputs.table(ports, {
      columns: ["portname", "country", "total", ...VESSELS, "portcalls"],
      header: {portname: "Port", country: "Country", portcalls: "Port calls", ...VESSEL_LABEL},
      format: Object.fromEntries(["total", ...VESSELS].map((c) => [c, tonnes])),
      select: false
    })}
  </details>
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

<p class="muted" style="font-size:12px">Headline figures leave out the ${provisionalDays} newest days, which PortWatch is still filling in. Year-on-year compares with the same 7 days 52 weeks earlier (weekday-aligned). Ro-ro ferries are left out (PortWatch misses most ferry freight); the totals still include what it captures. Cargo shipped from one EU port to another counts as unloaded too.</p>

```js
const trends = d3.group(rows(await sql`
  SELECT iso3, date, avg7 AS value FROM country_daily
  WHERE vessel_type = 'total' AND avg7 IS NOT NULL
    AND date BETWEEN CAST(${sparkStart.toISOString().slice(0, 10)} AS DATE) AND CAST(${kpis.window_end} AS DATE)
  ORDER BY date`), (d) => d.iso3);
const ranking = d3.sort(Object.keys(COUNTRY), (c) => -kpis.last7[c].total.tonnes).map((iso3) => {
  const week = kpis.last7[iso3];
  return {iso3, country: COUNTRY[iso3], ...week.total, ...Object.fromEntries(VESSELS.map((v) => [v, week[v].tonnes]))};
});
const share = (x) => `${(100 * x) / ranking[0].tonnes}%`; // bar lengths relative to the top country
```

<div class="card">
  <h2>Countries</h2>
  <h3>Tonnes unloaded in the 7 days to ${d3.utcFormat("%d %b %Y")(latest)}, with the trend over the last 90 days (7-day average, each on its own scale)</h3>
  ${legend(VESSELS, pal.vessel)}
  <ol class="ranking">${ranking.map((c) => html`<li>
    <span>${c.country}</span>
    <span class="bar">${VESSELS.map((v) => html`<i style="width: ${share(c[v])}; background: ${pal.vessel[v]}" title="${c.country}, ${VESSEL_LABEL[v]}: ${tonnes(c[v])}"></i>`)}</span>
    <b>${tonnes(c.tonnes)}</b>
    <span class="trend">${sparkline(trends.get(c.iso3), {color: pal.ink2, width: 120, height: 28})}</span>
    ${delta(c.yoy_pct, "YoY")}
  </li>`)}</ol>
  <details>
    <summary>Countries table</summary>
    ${Inputs.table(ranking, {
      columns: ["country", "tonnes", ...VESSELS, "wow_pct", "yoy_pct"],
      header: {country: "Country", tonnes: "All vessels", wow_pct: "vs previous week", yoy_pct: "vs last year", ...VESSEL_LABEL},
      format: {...Object.fromEntries(["tonnes", ...VESSELS].map((c) => [c, tonnes])), wow_pct: pct, yoy_pct: pct},
      rows: 23,
      select: false
    })}
  </details>
</div>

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
const start = days === Infinity ? d3.min(europe, (d) => d.date) : d3.utcDay.offset(latest, -days);
const avgCol = smooth === "7-day" ? "avg7" : "avg28";
const stacked = europe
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
const series = europe.filter((d) => d.vessel_type === focus && d.avg28 != null);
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
  europe.filter((d) => d.date >= start && VESSELS.includes(d.vessel_type)),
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
