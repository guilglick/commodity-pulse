// Reusable Plot charts. Mark specs: 2px lines, ~10% area washes, hairline grid,
// a crosshair tooltip that lists every series at the hovered date.
import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";
import * as Inputs from "npm:@observablehq/inputs";
import {html} from "npm:htl";
import {resize} from "observablehq:stdlib";
import {VESSELS, VESSEL_LABEL, VESSEL_HINT, COUNTRY, tonnes, delta, swatch, legend} from "./theme.js";

const fmtDay = d3.utcFormat("%a %d %b %Y");

/**
 * Stacked area by vessel type over time.
 * data: long rows {date, vessel_type, value}; one tooltip lists every type at the date.
 */
export function stackedArea(data, {pal, width, height = 340}) {
  const byDate = d3.rollups(data, (v) => Object.fromEntries(v.map((d) => [d.vessel_type, d.value])), (d) => +d.date)
    .map(([t, o]) => ({date: new Date(t), ...o, total: VESSELS.reduce((s, k) => s + (o[k] ?? 0), 0)}));
  return Plot.plot({
    width,
    height,
    marginLeft: 56,
    color: pal.color,
    y: {grid: true, label: "tonnes / day", tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.areaY(data, {x: "date", y: "value", fill: "vessel_type", order: VESSELS, curve: "monotone-x"}),
      // Surface-coloured gap between stacked bands; none above the top one, which it would hide when thin
      Plot.lineY(data.filter((d) => d.vessel_type !== VESSELS.at(-1)), Plot.stackY2({x: "date", y: "value", z: "vessel_type", order: VESSELS, stroke: "var(--theme-background)", strokeWidth: 1.5, curve: "monotone-x"})),
      // Outline of the top band: cream would fade into a white card
      Plot.lineY(byDate, {x: "date", y: "total", stroke: pal.line[VESSELS.at(-1)], strokeWidth: 1, curve: "monotone-x"}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.ruleX(byDate, Plot.pointerX({x: "date", stroke: pal.ink2, strokeWidth: 1})),
      Plot.tip(byDate, Plot.pointerX({
        x: "date",
        y: "total",
        title: (d) => [
          fmtDay(d.date),
          `${tonnes(d.total)}  total`,
          ...VESSELS.map((v) => `${tonnes(d[v])}  ${VESSEL_LABEL[v]}`)
        ].join("\n")
      }))
    ]
  });
}

/**
 * Two lines (this period vs a year earlier) with end labels instead of a legend.
 * data: rows {date, current, lastYear}
 */
export function versusLastYear(data, {pal, color, width, height = 260}) {
  const last = data.at(-1);
  // The higher label sits above its line end and the lower one below, so they never overlap
  const [now, before] = last?.current >= last?.lastYear ? ["bottom", "top"] : ["top", "bottom"];
  return Plot.plot({
    width,
    height,
    marginLeft: 56,
    marginRight: 90,
    y: {grid: true, label: "tonnes / day (28-day avg)", tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.lineY(data, {x: "date", y: "lastYear", stroke: pal.past, strokeWidth: 2, curve: "monotone-x"}),
      Plot.lineY(data, {x: "date", y: "current", stroke: color, strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot([last], {x: "date", y: "current", r: 4, fill: color, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.text([last], {x: "date", y: "current", text: () => "This year", dx: 8, lineAnchor: now, textAnchor: "start", fill: pal.ink}),
      Plot.text([last], {x: "date", y: "lastYear", text: () => "Year before", dx: 8, lineAnchor: before, textAnchor: "start", fill: pal.ink2}),
      Plot.ruleX(data, Plot.pointerX({x: "date", stroke: pal.ink2})),
      Plot.tip(data, Plot.pointerX({
        x: "date",
        y: "current",
        title: (d) => `${fmtDay(d.date)}\n${tonnes(d.current)}  this year\n${tonnes(d.lastYear)}  year before`
      }))
    ]
  });
}

/**
 * Tile sparkline: one series, no axes, a soft area under a 2px line and a dot on the last value.
 * data: rows {date, value}; hover shows the date and value.
 */
export function sparkline(data, {color, width, height = 44}) {
  const last = data.at(-1);
  return Plot.plot({
    width,
    height,
    margin: 4,
    marginRight: 6,
    x: {axis: null},
    y: {axis: null, zero: true},
    marks: [
      Plot.areaY(data, {x: "date", y: "value", fill: color, fillOpacity: 0.12, curve: "monotone-x"}),
      Plot.lineY(data, {x: "date", y: "value", stroke: color, strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot([last], {x: "date", y: "value", r: 3.5, fill: color, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.ruleX(data, Plot.pointerX({x: "date", stroke: color, strokeOpacity: 0.4})),
      Plot.tip(data, Plot.pointerX({x: "date", y: "value", title: (d) => `${fmtDay(d.date)}\n${tonnes(d.value)} / day (7-day avg)`}))
    ]
  });
}

/** The biggest ports, skipping any within `gap` degrees of one already picked (labels would collide). */
function labelledPorts(ports, count, gap) {
  const picked = [];
  for (const p of d3.sort(ports, (d) => -d.total)) {
    if (picked.length === count) break;
    if (picked.every((q) => Math.hypot(p.lat - q.lat, (p.lon - q.lon) * 0.6) > gap)) picked.push(p);
  }
  return picked;
}

/**
 * Bubble map of ports, framed on the ports given; a mouse click opens the port under the pointer.
 * ports: rows {portname, iso3, lat, lon, total, [vessel types], portcalls, group}; `group` is a key of `colors`.
 * countries: GeoJSON features named as in COUNTRY.
 */
export function portMap(ports, {pal, colors, countries, width}) {
  const narrow = width < 600;
  const active = ports.filter((d) => d.total > 0);
  const radius = d3.scaleSqrt([0, d3.max(active, (d) => d.total)], [0, narrow ? 20 : 40]);
  const covered = new Set(Object.values(COUNTRY));
  const chart = Plot.plot({
    width,
    height: narrow ? width * 1.15 : Math.min(760, width * 0.72),
    margin: 0,
    projection: {
      type: "conic-conformal", parallels: [40, 60], rotate: [-12, 0], inset: narrow ? 14 : 32,
      domain: {type: "MultiPoint", coordinates: ports.map((d) => [d.lon, d.lat])}
    },
    r: {type: "identity"},
    marks: [
      Plot.sphere({fill: pal.sea, stroke: "none"}),
      Plot.geo(countries, {fill: (d) => (covered.has(d.properties.name) ? pal.covered : pal.land), stroke: pal.border, strokeWidth: 0.5}),
      Plot.dot(active, {
        x: "lon", y: "lat", r: (d) => Math.max(2, radius(d.total)),
        fill: (d) => colors[d.group], fillOpacity: 0.5, // see-through, so overlapping ports stay visible
        stroke: (d) => colors[d.group], strokeWidth: 1.25, sort: {channel: "r", order: "descending"}
      }),
      // One text mark per label, so each sits just above its own bubble
      ...labelledPorts(active, narrow ? 4 : 9, narrow ? 6 : 3).map((p) => Plot.text([p], {
        x: "lon", y: "lat", dy: -radius(p.total) - 4, lineAnchor: "bottom",
        text: (d) => `${d.portname}\n${tonnes(d.total)}`, fill: pal.ink, fontSize: narrow ? 10 : 12, fontWeight: 600,
        stroke: pal.covered, strokeWidth: 3
      })),
      Plot.tip(active, Plot.pointer({
        x: "lon", y: "lat",
        title: (d) => [
          `${d.portname}, ${COUNTRY[d.iso3]}`,
          `${tonnes(d.total)}  all vessels`,
          ...VESSELS.filter((v) => d[v] > 0).map((v) => `${tonnes(d[v])}  ${VESSEL_LABEL[v]}`),
          `${d.portcalls} port calls`
        ].join("\n")
      }))
    ]
  });
  chart.addEventListener("input", () => { chart.style.cursor = chart.value ? "pointer" : ""; });
  chart.addEventListener("click", (event) => {
    // A tap only shows the tooltip: on a phone it is the one way to read it
    if (chart.value && event.pointerType !== "touch") location.href = `./port?id=${chart.value.portid}`;
  });
  return chart;
}

// ---------- Blocks shared by the overview and the country page ----------
// week: one entry of kpis.last7; daily: rows of country_daily for one country (or "EUR"), oldest first.

/** Headline figure: tonnes of the week, against the week before and a year ago. */
export function headline(week, end) {
  return html`<div class="hero">
  <span class="value">${tonnes(week.total.tonnes)}</span>
  <span class="label">unloaded in the 7 days to ${d3.utcFormat("%d %b")(end)}</span>
  ${delta(week.total.wow_pct, "vs previous week")}
  ${delta(week.total.yoy_pct, "vs same week last year")}
</div>`;
}

/** One tile per vessel type, with the 7-day average since `since` as a sparkline. */
export function vesselTiles(week, daily, {pal, since}) {
  const spark = (v) => daily.filter((d) => d.vessel_type === v && d.date >= since && d.avg7 != null).map((d) => ({date: d.date, value: d.avg7}));
  return html`<div class="grid grid-cols-4">${VESSELS.map((v) => html`<div class="card tile">
  <div class="label">${swatch(pal.vessel[v])}${VESSEL_LABEL[v]}</div>
  <div class="value">${tonnes(week[v].tonnes)}</div>
  ${delta(week[v].yoy_pct, "YoY")}
  <div class="spark">${resize((width) => sparkline(spark(v), {color: pal.line[v], width}))}</div>
  <div class="hint">${VESSEL_HINT[v]}</div>
</div>`)}</div>`;
}

/**
 * Ranking: a line per item with a bar split by vessel type, a trend and the year-on-year change.
 * items: {name, href (optional), tonnes, [vessel types], trend: rows {date, value}, yoy_pct}, biggest first.
 */
export function rankedBars(items, {pal}) {
  const share = (x) => `${(100 * x) / (items[0].tonnes || 1)}%`;
  return html`<ol class="ranking">${items.map((c) => html`<li>
    <span>${c.href ? html`<a href=${c.href}>${c.name}</a>` : c.name}</span>
    <span class="bar">${VESSELS.map((v) => html`<i style="width: ${share(c[v])}; background: ${pal.vessel[v]}; box-shadow: inset 0 0 0 1px ${pal.line[v]}" title="${c.name}, ${VESSEL_LABEL[v]}: ${tonnes(c[v])}"></i>`)}</span>
    <b>${tonnes(c.tonnes)}</b>
    <span class="trend">${sparkline(c.trend, {color: pal.ink2, width: 120, height: 28})}</span>
    ${delta(c.yoy_pct, "YoY")}
  </li>`)}</ol>`;
}

/** Filters of `dailyHistory`; the value is {period, smooth, focus}. */
export function historyFilters() {
  return Inputs.form({
    period: Inputs.radio(["3 months", "1 year", "3 years", "All"], {label: "Period", value: "1 year"}),
    smooth: Inputs.radio(["7-day", "28-day"], {label: "Smoothing", value: "28-day"}),
    focus: Inputs.select(["total", ...VESSELS], {label: "Year-on-year focus", value: "total", format: (v) => VESSEL_LABEL[v]})
  }, {template: (inputs) => html`<div class="filters">${Object.values(inputs)}</div>`});
}

/** Daily imports by vessel type, this year against the year before, and the weekly totals table. */
export function dailyHistory(daily, {pal, period, smooth, focus}) {
  const days = {"3 months": 91, "1 year": 365, "3 years": 3 * 365, All: Infinity}[period];
  const start = days === Infinity ? daily[0].date : d3.utcDay.offset(daily.at(-1).date, -days);
  const shown = daily.filter((d) => d.date >= start && VESSELS.includes(d.vessel_type));
  const average = smooth === "7-day" ? "avg7" : "avg28";
  const stacked = shown.filter((d) => d[average] != null).map((d) => ({...d, value: d[average]}));
  return html`<div class="card">
  <h2>Daily imports by vessel type</h2>
  <h3>${smooth} rolling average, tonnes per day</h3>
  ${legend(VESSELS, pal.vessel)}
  ${resize((width) => stackedArea(stacked, {pal, width}))}
</div>
<div class="card">
  <h2>${VESSEL_LABEL[focus]}: this year vs the year before</h2>
  <h3>28-day rolling average, compared with the same weekday 52 weeks earlier</h3>
  ${resize((width) => versusLastYear(yearOnYear(daily, focus, start), {pal, color: focus === "total" ? pal.ink : pal.line[focus], width}))}
</div>
<details>
  <summary>Weekly totals table</summary>
  ${weeklyTotals(shown)}
</details>`;
}

/** The 28-day average of one vessel type against the same date 52 weeks earlier. */
function yearOnYear(daily, vesselType, start) {
  const series = daily.filter((d) => d.vessel_type === vesselType && d.avg28 != null);
  const byTime = new Map(series.map((d) => [+d.date, d.avg28]));
  return series
    .filter((d) => d.date >= start)
    .map((d) => ({date: d.date, current: d.avg28, lastYear: byTime.get(+d3.utcDay.offset(d.date, -364))}))
    .filter((d) => d.lastYear != null);
}

/** Table of tonnes per calendar week, so every charted value can be read without hovering. */
function weeklyTotals(daily) {
  const weekly = d3.rollups(daily, (v) => d3.sum(v, (d) => d.tonnes), (d) => +d3.utcMonday.floor(d.date), (d) => d.vessel_type)
    .map(([w, vs]) => ({week: new Date(w), ...Object.fromEntries(vs)}))
    .sort((a, b) => b.week - a.week);
  return Inputs.table(weekly, {
    columns: ["week", ...VESSELS],
    header: {week: "Week of", ...VESSEL_LABEL},
    format: {week: d3.utcFormat("%d %b %Y"), ...Object.fromEntries(VESSELS.map((v) => [v, tonnes]))},
    rows: 12
  });
}
