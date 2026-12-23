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
import {VESSELS, VESSEL_LABEL, COUNTRY, palette, tonnes, pct, legend, rows} from "./components/theme.js";
import {portMap, headline, vesselTiles, rankedBars, historyFilters, dailyHistory} from "./components/charts.js";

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
```

<p class="eyebrow">Overview · all cargo</p>

# Europe seaborne imports

<p class="subtitle">Daily cargo unloaded at ${ports.length} ports in the 22 EU countries with a coast, estimated from vessel movements (AIS). Data through <b>${d3.utcFormat("%d %B %Y")(new Date(kpis.latest_date))}</b> · ${kpis.lag_days}-day publication lag.</p>

<div>${headline(k, latest)}</div>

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
  <p class="muted">Bubble area shows tonnes; colour shows the vessel type that unloaded the most. Click a bubble for the port's detail. Not on the map: ${atlantic.length} ports in the Canaries, Madeira and the Azores (${tonnes(d3.sum(atlantic, (p) => p.total))}).</p>
  <details>
    <summary>All ports table</summary>
    ${Inputs.table(ports, {
      columns: ["portname", "country", "total", ...VESSELS, "portcalls"],
      header: {portname: "Port", country: "Country", portcalls: "Port calls", ...VESSEL_LABEL},
      format: {
        portname: (name, i, data) => html`<a href="./port?id=${data[i].portid}">${name}</a>`,
        ...Object.fromEntries(["total", ...VESSELS].map((c) => [c, tonnes]))
      },
      select: false
    })}
  </details>
</div>

<div>${vesselTiles(k, europe, {pal, since: sparkStart})}</div>

<p class="muted" style="font-size:12px">Headline figures leave out the ${provisionalDays} newest days, which PortWatch is still filling in. Year-on-year compares with the same 7 days 52 weeks earlier (weekday-aligned). Ro-ro ferries are left out (PortWatch misses most ferry freight); the totals still include what it captures. Cargo shipped from one EU port to another counts as unloaded too.</p>

```js
const trends = d3.group(rows(await sql`
  SELECT iso3, date, avg7 AS value FROM country_daily
  WHERE vessel_type = 'total' AND avg7 IS NOT NULL
    AND date BETWEEN CAST(${sparkStart.toISOString().slice(0, 10)} AS DATE) AND CAST(${kpis.window_end} AS DATE)
  ORDER BY date`), (d) => d.iso3);
const ranking = d3.sort(Object.keys(COUNTRY), (c) => -kpis.last7[c].total.tonnes).map((iso3) => {
  const week = kpis.last7[iso3];
  return {iso3, name: COUNTRY[iso3], href: `./country?id=${iso3}`, trend: trends.get(iso3), ...week.total, ...Object.fromEntries(VESSELS.map((v) => [v, week[v].tonnes]))};
});
```

<div class="card">
  <h2>Countries</h2>
  <h3>Tonnes unloaded in the 7 days to ${d3.utcFormat("%d %b %Y")(latest)}, with the trend over the last 90 days (7-day average, each on its own scale). Click a country for its detail.</h3>
  ${legend(VESSELS, pal.vessel)}
  ${rankedBars(ranking, {pal})}
  <details>
    <summary>Countries table</summary>
    ${Inputs.table(ranking, {
      columns: ["name", "tonnes", ...VESSELS, "wow_pct", "yoy_pct"],
      header: {name: "Country", tonnes: "All vessels", wow_pct: "vs previous week", yoy_pct: "vs last year", ...VESSEL_LABEL},
      format: {...Object.fromEntries(["tonnes", ...VESSELS].map((c) => [c, tonnes])), wow_pct: pct, yoy_pct: pct},
      rows: 23,
      select: false
    })}
  </details>
</div>

```js
const options = view(historyFilters());
```

<div>${dailyHistory(europe, {pal, ...options})}</div>
