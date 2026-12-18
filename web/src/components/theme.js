// Shared palette, labels and formatting.
// Colours follow the vessel type (the entity), never its rank, on every page.
// Light/dark steps come from the validated reference palette (see the dataviz skill).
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

const LIGHT = {tanker: "#257de0", dry_bulk: "#f47230", container: "#00b894", general_cargo: "#f2a600"};
const DARK = {tanker: "#338ced", dry_bulk: "#e76624", container: "#00a888", general_cargo: "#d28e05"};

export function palette(dark) {
  const c = dark ? DARK : LIGHT;
  return {
    vessel: c,
    other: dark ? "#6b6b6b" : "#a3a3a3",
    sea: dark ? "#0f1720" : "#eef4fa",
    land: dark ? "#1c1c1c" : "#f7f7f5",
    france: dark ? "#2a2a2a" : "#ffffff",
    border: dark ? "#474747" : "#c2c2c2",
    ink: dark ? "#efefef" : "#191919",
    ink2: dark ? "#9c9c9c" : "#666666",
    critical: "#dc3c3d",
    color: {domain: VESSELS, range: VESSELS.map((v) => c[v])}
  };
}

// Goods families (supply pages only), in stacking order: liquid families, then dry. The four
// energy families get hues vessel types do not use on these pages; the two residual families
// are greys ("Other"). Checked with the dataviz validator in this order: every adjacent pair
// passes CVD and normal-vision separation in light and dark mode.
export const FAMILIES = ["crude_oil", "refined_products", "lng", "other_liquid_bulk", "coal", "other_dry_bulk"];
export const ENERGY = ["crude_oil", "refined_products", "lng", "coal"];

export const FAMILY_LABEL = {
  crude_oil: "Crude oil",
  refined_products: "Refined products",
  lng: "LNG",
  other_liquid_bulk: "Other liquid bulk",
  coal: "Coal",
  other_dry_bulk: "Other dry bulk"
};

export const FAMILY_HINT = {
  crude_oil: "Refinery feedstock, by tanker",
  refined_products: "Diesel, jet fuel, gasoline… by tanker",
  lng: "Liquefied natural gas, by LNG carrier",
  coal: "Steel mills and power plants, by bulk carrier"
};

const FAMILY_LIGHT = {crude_oil: "#6a4ce2", refined_products: "#00b894", lng: "#f2a600", other_liquid_bulk: "#a3a3a3", coal: "#008a17", other_dry_bulk: "#c7c7c7"};
const FAMILY_DARK = {crude_oil: "#9887ef", refined_products: "#00a888", lng: "#d28e05", other_liquid_bulk: "#6b6b6b", coal: "#0aac23", other_dry_bulk: "#4a4a4a"};

export function familyPalette(dark) {
  const c = dark ? FAMILY_DARK : FAMILY_LIGHT;
  return {family: c, color: {domain: FAMILIES, range: FAMILIES.map((f) => c[f])}};
}

// Eurostat cargo codes mapped onto the matching vessel type, so colours agree across sources
export const CARGO_TO_VESSEL = {LBK: "tanker", DBK: "dry_bulk", LCNT: "container", OTH: "general_cargo"};
export const CARGO_LABEL = {LBK: "Liquid bulk", DBK: "Dry bulk", LCNT: "Containers", OTH: "Other cargo"};

/** Compact tonnage: 950 t · 12.3 kt · 4.56 Mt */
export function tonnes(x) {
  if (x == null || Number.isNaN(x)) return "–";
  const a = Math.abs(x);
  if (a >= 1e6) return `${d3.format(".3~")(x / 1e6)} Mt`;
  if (a >= 1e3) return `${d3.format(".3~")(x / 1e3)} kt`;
  return `${d3.format(",.0f")(x)} t`;
}

export const pct = (x) => (x == null || !Number.isFinite(x) ? "–" : `${x > 0 ? "+" : ""}${d3.format(".1f")(x)}%`);

/** Signed delta chip; ±1% counts as flat. Higher imports are neither good nor bad, only up/down. */
export function delta(x, vs) {
  const cls = x == null || !Number.isFinite(x) || Math.abs(x) < 1 ? "flat" : x > 0 ? "up" : "down";
  const arrow = cls === "up" ? "▲" : cls === "down" ? "▼" : "■";
  const span = document.createElement("span");
  span.className = `delta ${cls}`;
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
