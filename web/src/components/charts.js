// Reusable Plot charts. Mark specs: 2px lines, ~10% area washes, hairline grid,
// a crosshair tooltip that lists every series at the hovered date.
import * as Plot from "npm:@observablehq/plot";
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, COUNTRY, tonnes} from "./theme.js";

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
 * Bubble map of ports, framed on the ports given.
 * ports: rows {portname, iso3, lat, lon, total, [vessel types], portcalls, group}; `group` is a key of `colors`.
 * countries: GeoJSON features named as in COUNTRY.
 */
export function portMap(ports, {pal, colors, countries, width}) {
  const narrow = width < 600;
  const active = ports.filter((d) => d.total > 0);
  const radius = d3.scaleSqrt([0, d3.max(active, (d) => d.total)], [0, narrow ? 20 : 40]);
  const covered = new Set(Object.values(COUNTRY));
  return Plot.plot({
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
        fill: (d) => colors[d.group], fillOpacity: 0.82,
        stroke: pal.covered, strokeWidth: 1, sort: {channel: "r", order: "descending"}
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
}
