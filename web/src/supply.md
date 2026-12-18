---
title: Energy supply
---

```js
import * as d3 from "npm:d3";
import {FAMILIES, ENERGY, FAMILY_LABEL, FAMILY_HINT, familyPalette, palette, tonnes, delta, swatch, legend, rows} from "./components/theme.js";
import {stackedArea, sparkline} from "./components/charts.js";

const kpis = FileAttachment("data/kpis.json").json();
const nationalTable = FileAttachment("data/supply_national.parquet").parquet();
const monthlyTable = FileAttachment("data/backtest_monthly.parquet").parquet();
const summaryTable = FileAttachment("data/backtest_summary.parquet").parquet();
```

```js
const pal = palette(dark);
const fam = familyPalette(dark);
// Same cut-off as the overview: the newest days are still being filled in by PortWatch
const end = new Date(kpis.window_end);
const national = rows(nationalTable).filter((d) => d.date <= end);
const monthly = rows(monthlyTable, ["month"]);
const summary = rows(summaryTable, ["first_month", "last_month"]);
const fmtDay = d3.utcFormat("%d %b %Y");
const sparkStart = d3.utcDay.offset(end, -90);
const spark = (f) => national.filter((d) => d.family === f && d.date >= sparkStart && d.avg7 != null).map((d) => ({date: d.date, value: d.avg7}));
```

<p class="eyebrow">Energy · by goods family</p>

# France energy supply by sea

<p class="subtitle">Crude oil, refined products, LNG and coal unloaded at the 7 main port authorities, estimated daily from vessel movements and each port's goods mix. Data through <b>${fmtDay(end)}</b>.</p>

<div class="grid grid-cols-4">
${ENERGY.map((f) => {
  const k = kpis.supply[f];
  return html`<div class="card tile">
    <div class="label">${swatch(fam.family[f])}${FAMILY_LABEL[f]}</div>
    <div class="value">${tonnes(k.tonnes)}</div>
    ${delta(k.yoy_pct, "YoY")} ${delta(k.wow_pct, "vs previous week")}
    <div class="spark">${resize((width) => sparkline(spark(f), {color: fam.family[f], width}))}</div>
    ${k.anomaly ? html`<div class="badge">⚠ Unusual week · z = ${d3.format("+.1f")(k.zscore)}</div>` : ""}
    <div class="hint">${FAMILY_HINT[f]}</div>
  </div>`;
})}
</div>

<p class="muted" style="font-size:12px">Tonnes over the 7 days to ${fmtDay(end)}, compared with the previous 7 days and the same 7 days 52 weeks earlier. An unusual week is a 7-day average at least 2.5 standard deviations from the previous 90 days.</p>

```js
const periodInput = Inputs.radio(["1 year", "3 years", "All"], {label: "Period", value: "1 year"});
const smoothInput = Inputs.radio(["7-day", "28-day"], {label: "Smoothing", value: "28-day"});
display(html`<div class="filters">${periodInput}${smoothInput}</div>`);
const period = Generators.input(periodInput);
const smooth = Generators.input(smoothInput);
```

```js
const days = {"1 year": 365, "3 years": 3 * 365, All: Infinity}[period];
const start = days === Infinity ? d3.min(national, (d) => d.date) : d3.utcDay.offset(end, -days);
const shown = national.filter((d) => d.date >= start);
const avgCol = smooth === "7-day" ? "avg7" : "avg28";
const stacked = shown.filter((d) => d[avgCol] != null).map((d) => ({date: d.date, family: d.family, value: d[avgCol]}));
```

<div class="card">
  <h2>Daily supply by goods family</h2>
  <h3>${smooth} rolling average, tonnes per day, 7 scope ports</h3>
  ${legend(FAMILIES, fam.family, FAMILY_LABEL)}
  ${resize((width) => stackedArea(stacked, {pal, width, keys: FAMILIES, labels: FAMILY_LABEL, color: fam.color, series: "family"}))}
</div>

```js
// Unusual weeks: consecutive flagged days of one energy family make one episode
const episodes = ENERGY.flatMap((f) => {
  const out = [];
  for (const d of shown.filter((d) => d.family === f)) {
    const last = out.at(-1);
    if (!d.anomaly) continue;
    if (last && +d3.utcDay.offset(last.end, 1) === +d.date) {
      last.end = d.date;
      if (Math.abs(d.zscore) > Math.abs(last.z)) last.z = d.zscore;
    } else out.push({family: f, start: d.date, end: d.date, z: d.zscore});
  }
  return out;
}).sort((a, b) => b.end - a.end);
```

<div class="card">
  <h2>Unusual weeks</h2>
  <h3>Episodes where a family's 7-day average left its usual range, in the selected period. Most recent first</h3>
  ${episodes.length ? Inputs.table(episodes, {
    columns: ["family", "start", "end", "z"],
    header: {family: "Family", start: "From", end: "To", z: "Peak z"},
    format: {
      family: (f) => html`<span class="legend-item">${swatch(fam.family[f])}${FAMILY_LABEL[f]}</span>`,
      start: fmtDay,
      end: (d) => +d === +end ? html`${fmtDay(d)} <b>(ongoing)</b>` : fmtDay(d),
      z: (z) => `${z < 0 ? "▼ below" : "▲ above"} usual, ${d3.format("+.1f")(z)}`
    },
    select: false,
    rows: 10
  }) : html`<p class="muted">No unusual week in this period.</p>`}
</div>

## How good is the estimate?

<p class="muted">Each month, the estimate for the 7 ports is compared with France's official imports (SDES), which also count other ports, pipelines, rail and road. The shaded range is where the official figure has been, given the estimate, in 80% of past months. It is not a correction: the estimate is shown as measured.</p>

```js
const officialByMonth = new Map(monthly.map((d) => [`${d.family}|${+d.month}`, d]));
const perDay = (d) => d.tonnes_official / d3.utcDay.count(d.month, d3.utcMonth.offset(d.month, 1));

function checkChart(f, width) {
  const series = shown.filter((d) => d.family === f && d.avg28 != null);
  const official = monthly.filter((d) => d.family === f && d.month >= d3.utcMonth.floor(start))
    .map((d) => ({date: d3.utcDay.offset(d.month, 14), value: perDay(d)}));
  const color = fam.family[f];
  return Plot.plot({
    width, height: 260, marginLeft: 56,
    y: {grid: true, label: "tonnes / day", tickFormat: tonnes, zero: true},
    x: {label: null},
    marks: [
      Plot.areaY(series, {x: "date", y1: "avg28_official_low", y2: "avg28_official_high", fill: color, fillOpacity: 0.15, curve: "monotone-x"}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.lineY(series, {x: "date", y: "avg28", stroke: color, strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot(official, {x: "date", y: "value", r: 4, fill: pal.ink, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.ruleX(series, Plot.pointerX({x: "date", stroke: pal.ink2})),
      Plot.tip(series, Plot.pointerX({x: "date", y: "avg28", title: (d) => {
        const o = officialByMonth.get(`${f}|${+d3.utcMonth.floor(d.date)}`);
        return [
          fmtDay(d.date),
          `${tonnes(d.avg28)} / day  estimate (28-day avg)`,
          `${tonnes(d.avg28_official_low)} – ${tonnes(d.avg28_official_high)}  plausible official`,
          o ? `${tonnes(perDay(o))} / day  official, month average` : "official: not published yet"
        ].join("\n");
      }}))
    ]
  });
}
const checkKeys = ["estimate", "range", "official"];
const checkLabels = {estimate: "Estimate, 28-day average", range: "Plausible official range (80%)", official: "Official, monthly average per day"};
```

<div class="grid grid-cols-2">
${summary.map((s) => html`<div class="card">
  <h2>${FAMILY_LABEL[s.family]}</h2>
  <h3>Estimate ÷ official: median ${d3.format(".0%")(s.ratio_median)}, 80% of months between ${d3.format(".0%")(s.ratio_p10)} and ${d3.format(".0%")(s.ratio_p90)} (${s.months} months from ${d3.utcFormat("%b %Y")(s.first_month)})</h3>
  ${legend(checkKeys, {estimate: fam.family[s.family], range: fam.family[s.family] + "33", official: pal.ink}, checkLabels)}
  ${resize((width) => checkChart(s.family, width))}
</div>`)}
</div>

<p class="muted" style="font-size:13px">Crude oil runs about 10% below official imports: PortWatch tonnage is itself an estimate from ship draught. Refined products run lower because some arrive by pipeline, rail, road or through other ports. Refined bands are measured from 2022, when the ratio stepped up. LNG has no official monthly series in tonnes yet; the port pages compare it with annual port statistics.</p>

<details>
  <summary>Monthly comparison table</summary>
  ${Inputs.table(monthly.slice().sort((a, b) => b.month - a.month), {
    columns: ["month", "family", "tonnes_est", "tonnes_official", "ratio"],
    header: {month: "Month", family: "Family", tonnes_est: "Estimate (7 ports)", tonnes_official: "Official (France)", ratio: "Estimate ÷ official"},
    format: {month: d3.utcFormat("%b %Y"), family: (f) => FAMILY_LABEL[f], tonnes_est: tonnes, tonnes_official: tonnes, ratio: d3.format(".0%")},
    select: false
  })}
</details>

<details>
  <summary>Daily supply table</summary>
  ${Inputs.table(shown.filter((d) => ENERGY.includes(d.family)).slice().reverse(), {
    columns: ["date", "family", "tonnes", "avg7", "avg28", "zscore"],
    header: {date: "Date", family: "Family", tonnes: "Tonnes", avg7: "7-day avg", avg28: "28-day avg", zscore: "z-score"},
    format: {date: fmtDay, family: (f) => FAMILY_LABEL[f], tonnes, avg7: tonnes, avg28: tonnes, zscore: d3.format("+.1f")},
    select: false
  })}
</details>
