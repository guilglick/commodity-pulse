// Reusable Plot charts. Mark specs: 2px lines, ~10% area washes, hairline grid,
// a crosshair tooltip that lists every series at the hovered date.
import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, tonnes} from "./theme.js";

const fmtDay = d3.utcFormat("%a %d %b %Y");

/**
 * Stacked area of a per-vessel series over time.
 * data: long rows {date, vessel_type, value}; one tooltip lists every vessel type at the date.
 */
export function stackedArea(data, {pal, width, height = 340, yLabel = "tonnes / day"}) {
  const byDate = d3.rollups(data, (v) => Object.fromEntries(v.map((d) => [d.vessel_type, d.value])), (d) => +d.date)
    .map(([t, o]) => ({date: new Date(t), ...o, total: VESSELS.reduce((s, k) => s + (o[k] ?? 0), 0)}));
  return Plot.plot({
    width,
    height,
    marginLeft: 56,
    color: pal.color,
    y: {grid: true, label: yLabel, tickFormat: tonnes},
    x: {label: null},
    marks: [
      Plot.areaY(data, {x: "date", y: "value", fill: "vessel_type", order: VESSELS, curve: "monotone-x", fillOpacity: 0.85}),
      // 2px surface-coloured gap between stacked bands
      Plot.lineY(data, Plot.stackY2({x: "date", y: "value", z: "vessel_type", order: VESSELS, stroke: "var(--theme-background)", strokeWidth: 1.5, curve: "monotone-x"})),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.ruleX(byDate, Plot.pointerX({x: "date", stroke: pal.ink2, strokeWidth: 1})),
      Plot.tip(byDate, Plot.pointerX({
        x: "date",
        y: "total",
        title: (d) => [
          fmtDay(d.date),
          `${tonnes(d.total)}  total`,
          ...VESSELS.map((k) => `${tonnes(d[k])}  ${VESSEL_LABEL[k]}`)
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
