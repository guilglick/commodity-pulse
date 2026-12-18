// Reusable Plot charts. Mark specs: 2px lines, ~10% area washes, hairline grid,
// a crosshair tooltip that lists every series at the hovered date.
import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, tonnes} from "./theme.js";

const fmtDay = d3.utcFormat("%a %d %b %Y");

/**
 * Stacked area of a categorical series over time (vessel types by default).
 * data: long rows {date, [series], value}; one tooltip lists every key at the date.
 * keys/labels/color/series switch it to another categorisation (e.g. goods families).
 */
export function stackedArea(data, {pal, width, height = 340, yLabel = "tonnes / day",
  keys = VESSELS, labels = VESSEL_LABEL, color = pal.color, series = "vessel_type"}) {
  const byDate = d3.rollups(data, (v) => Object.fromEntries(v.map((d) => [d[series], d.value])), (d) => +d.date)
    .map(([t, o]) => ({date: new Date(t), ...o, total: keys.reduce((s, k) => s + (o[k] ?? 0), 0)}));
  return Plot.plot({
    width,
    height,
    marginLeft: 56,
    color,
    y: {grid: true, label: yLabel, tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.areaY(data, {x: "date", y: "value", fill: series, order: keys, curve: "monotone-x", fillOpacity: 0.85}),
      // 2px surface-coloured gap between stacked bands
      Plot.lineY(data, Plot.stackY2({x: "date", y: "value", z: series, order: keys, stroke: "var(--theme-background)", strokeWidth: 1.5, curve: "monotone-x"})),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.ruleX(byDate, Plot.pointerX({x: "date", stroke: pal.ink2, strokeWidth: 1})),
      Plot.tip(byDate, Plot.pointerX({
        x: "date",
        y: "total",
        title: (d) => [
          fmtDay(d.date),
          `${tonnes(d.total)}  total`,
          ...keys.map((k) => `${tonnes(d[k])}  ${labels[k]}`)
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
  return Plot.plot({
    width,
    height,
    marginLeft: 56,
    marginRight: 90,
    y: {grid: true, label: "tonnes / day (28-day avg)", tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.lineY(data, {x: "date", y: "lastYear", stroke: pal.other, strokeWidth: 2, curve: "monotone-x"}),
      Plot.lineY(data, {x: "date", y: "current", stroke: color, strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot([last], {x: "date", y: "current", r: 4, fill: color, stroke: "var(--theme-background)", strokeWidth: 2}),
      Plot.text([last], {x: "date", y: "current", text: () => "This year", dx: 8, textAnchor: "start", fill: pal.ink}),
      Plot.text([last], {x: "date", y: "lastYear", text: () => "Year before", dx: 8, textAnchor: "start", fill: pal.ink2}),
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
