// Shared palette, labels and formatting.
// Colours follow the vessel type (the entity), never its rank, on every page.
// The owner chose the palette. The dark theme lightens navy and red, which vanish on dark cards.
import * as d3 from "npm:d3";

// Ro-ro is left out of the dashboard: PortWatch misses most ferry freight (0.5% of tonnes in 2025).
export const VESSELS = ["tanker", "dry_bulk", "container", "general_cargo"];

export const VESSEL_LABEL = {
  tanker: "Tanker",
  dry_bulk: "Dry bulk",
  container: "Container",
  general_cargo: "General cargo",
  total: "All vessels"
};

// What each vessel type carries: the "raw-material lens"
export const VESSEL_HINT = {
  tanker: "Crude, refined products, LNG, chemicals",
  dry_bulk: "Ores, coal, grain, fertilisers",
  container: "Manufactured & semi-finished goods",
  general_cargo: "Steel, timber, project cargo"
};

// The countries followed (see settings.py), named as in the world-atlas map
export const COUNTRY = {
  BEL: "Belgium", BGR: "Bulgaria", CYP: "Cyprus", DEU: "Germany", DNK: "Denmark", ESP: "Spain",
  EST: "Estonia", FIN: "Finland", FRA: "France", GRC: "Greece", HRV: "Croatia", IRL: "Ireland",
  ITA: "Italy", LTU: "Lithuania", LVA: "Latvia", MLT: "Malta", NLD: "Netherlands", POL: "Poland",
  PRT: "Portugal", ROU: "Romania", SVN: "Slovenia", SWE: "Sweden"
};

const LIGHT = {tanker: "#001427", dry_bulk: "#D98324", container: "#A40606", general_cargo: "#FBF2C0"};
const DARK = {...LIGHT, tanker: "#4A7FB0", container: "#C93030"};
// Lines and outlines: cream on white needs a darker edge to be seen
const LIGHT_LINE = {...LIGHT, general_cargo: "#B09A3C"};

export function palette(dark) {
  const c = dark ? DARK : LIGHT;
  return {
    vessel: c,
    line: dark ? DARK : LIGHT_LINE,
    other: "#b5b5b5",
    past: dark ? "#6b6b6b" : "#a3a3a3", // the year before
    sea: dark ? "#0f1720" : "#eef4fa",
    land: dark ? "#1c1c1c" : "#f7f7f5",
    covered: dark ? "#2a2a2a" : "#ffffff", // land of the countries followed
    border: dark ? "#474747" : "#c2c2c2",
    ink: dark ? "#efefef" : "#191919",
    ink2: dark ? "#9c9c9c" : "#666666",
    critical: "#dc3c3d",
    color: {domain: VESSELS, range: VESSELS.map((v) => c[v])}
  };
}

/** Compact tonnage: 950 t · 12.3 kt · 4.56 Mt */
export function tonnes(x) {
  if (x == null || Number.isNaN(x)) return "–";
  const a = Math.abs(x);
  if (a >= 1e6) return `${d3.format(".3~")(x / 1e6)} Mt`;
  if (a >= 1e3) return `${d3.format(".3~")(x / 1e3)} kt`;
  return `${d3.format(",.0f")(x)} t`;
}

export const pct = (x) => (x == null || !Number.isFinite(x) ? "–" : `${x > 0 ? "+" : ""}${d3.format(".1f")(x)}%`);

/** Signed delta chip, in grey: more imports are neither good nor bad. ±1% counts as flat. */
export function delta(x, vs) {
  const arrow = x == null || !Number.isFinite(x) || Math.abs(x) < 1 ? "■" : x > 0 ? "▲" : "▼";
  const span = document.createElement("span");
  span.className = "delta";
  span.textContent = `${arrow} ${pct(x)} ${vs}`;
  return span;
}

export function swatch(color) {
  const s = document.createElement("span");
  s.className = "swatch";
  s.style.background = color;
  return s;
}

/** HTML legend with rect keys (areas/bars), names inserted as text, never innerHTML. */
export function legend(keys, colors, labels = VESSEL_LABEL) {
  const div = document.createElement("div");
  div.className = "legend";
  for (const k of keys) {
    const item = document.createElement("span");
    item.append(swatch(colors[k]), document.createTextNode(labels[k] ?? k));
    div.append(item);
  }
  return div;
}

/** Parse Arrow/parquet dates (ms or Date) into JS Date objects. */
export const asDate = (d) => (d instanceof Date ? d : new Date(d));

/** Arrow table → array of plain objects with JS dates. */
export function rows(table, dateCols = ["date"]) {
  return Array.from(table, (r) => {
    const o = {...r};
    for (const c of dateCols) if (o[c] != null) o[c] = asDate(o[c]);
    return o;
  });
}
