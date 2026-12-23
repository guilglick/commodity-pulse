---
title: Country
sql:
  country_daily: ./data/country_daily.parquet
  port_weekly: ./data/port_weekly.parquet
  ports: ./data/ports.parquet
---

```js
import * as d3 from "npm:d3";
import {VESSELS, COUNTRY, palette, legend, rows} from "./components/theme.js";
import {headline, vesselTiles, rankedBars, historyFilters, dailyHistory} from "./components/charts.js";

const kpis = FileAttachment("data/kpis.json").json();
```

```js
const pal = palette(dark);
const latest = new Date(kpis.window_end); // last settled day, as on the overview
const fromUrl = new URLSearchParams(location.search).get("id");
const byName = d3.sort(Object.keys(COUNTRY), (c) => COUNTRY[c]);
const countryInput = Inputs.select(byName, {label: "Country", value: fromUrl in COUNTRY ? fromUrl : "FRA", format: (c) => COUNTRY[c]});
display(html`<div class="filters">${countryInput}</div>`);
const iso3 = Generators.input(countryInput);
```

```js
const daily = rows(await sql`
  SELECT date, vessel_type, tonnes, avg7, avg28 FROM country_daily
  WHERE iso3 = ${iso3} AND date <= CAST(${kpis.window_end} AS DATE) ORDER BY date`);
const weekly = rows(await sql`
  SELECT port_weekly.*, portname FROM port_weekly JOIN ports USING (portid)
  WHERE iso3 = ${iso3} ORDER BY week_end`, ["week_end"]);
```

```js
const week = kpis.last7[iso3];
const ports = d3.sort(d3.group(weekly, (d) => d.portid).values(), (weeks) => -weeks.at(-1).total);
const topPorts = ports.slice(0, 10).filter((weeks) => weeks.at(-1).total > 0).map((weeks) => {
  const [last, yearAgo] = [weeks.at(-1), weeks.at(-53).total];
  return {
    ...last,
    name: last.portname,
    href: `./port?id=${last.portid}`,
    tonnes: last.total,
    yoy_pct: yearAgo > 0 ? (last.total / yearAgo - 1) * 100 : null,
    trend: weeks.slice(-13).map((d) => ({date: d.week_end, value: d.total / 7}))
  };
});
```

<p class="eyebrow">Country · all cargo</p>

# ${COUNTRY[iso3]} seaborne imports

<p class="subtitle">Daily cargo unloaded at ${ports.length} ${ports.length === 1 ? "port" : "ports"}, estimated from vessel movements (AIS).</p>

<div>${headline(week, latest)}</div>

<div>${vesselTiles(week, daily, {pal, since: d3.utcDay.offset(latest, -90)})}</div>

<div class="card">
  <h2>Main ports</h2>
  <h3>Tonnes unloaded in the 7 days to ${d3.utcFormat("%d %b %Y")(latest)}, with the trend over the last 13 weeks (each on its own scale). Click a port for its detail.</h3>
  ${legend(VESSELS, pal.vessel)}
  ${topPorts.length ? rankedBars(topPorts, {pal}) : "Nothing unloaded this week."}
</div>

```js
const options = view(historyFilters());
```

<div>${dailyHistory(daily, {pal, ...options})}</div>
