---
title: Quarterly check
---

```js
import * as d3 from "npm:d3";
import {VESSELS, VESSEL_LABEL, CARGO_TO_VESSEL, CARGO_LABEL, palette, tonnes, legend, rows} from "./components/theme.js";

const cargoTable = FileAttachment("data/eurostat_cargo.parquet").parquet();
const compareTable = FileAttachment("data/quarterly_compare.parquet").parquet();
```

```js
const pal = palette(dark);
const cargo = rows(cargoTable, ["quarter_start"]);
const compare = rows(compareTable, ["quarter_start"]);
const CARGOS = Object.keys(CARGO_TO_VESSEL);
const cargoColors = Object.fromEntries(CARGOS.map((c) => [c, pal.vessel[CARGO_TO_VESSEL[c]]]));
```

# Official statistics vs vessel tracking

<p class="subtitle">Eurostat publishes what French ports actually handled, quarterly and months late. PortWatch estimates it daily from ship movements. This page checks one against the other.</p>

```js
const national = cargo.filter((d) => d.locode === "FR" && CARGOS.includes(d.cargo));
const quarterLabel = (d) => `${d.getUTCFullYear()} Q${Math.floor(d.getUTCMonth() / 3) + 1}`;
```

<div class="card">
  <h2>France inward cargo by type (Eurostat)</h2>
  <h3>Gross weight of goods unloaded per quarter, main ports</h3>
  ${legend(CARGOS, cargoColors, CARGO_LABEL)}
  ${resize((width) => Plot.plot({
    width, height: 320, marginLeft: 56,
    color: {domain: CARGOS, range: CARGOS.map((c) => cargoColors[c])},
    y: {grid: true, label: "tonnes / quarter", tickFormat: tonnes},
    x: {label: null, tickFormat: (d) => d.getUTCMonth() === 0 ? String(d.getUTCFullYear()) : "", interval: "3 months"},
    marks: [
      Plot.rectY(national, Plot.stackY({x: "quarter_start", interval: "3 months", y: "tonnes", fill: "cargo", order: CARGOS,
        insetLeft: 1.5, insetRight: 1.5, stroke: "var(--theme-background)", strokeWidth: 1})),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.tip(national, Plot.pointer(Plot.stackY({x: "quarter_start", interval: "3 months", y: "tonnes", z: "cargo", order: CARGOS,
        title: (d) => `${tonnes(d.tonnes)}  ${CARGO_LABEL[d.cargo]}\n${quarterLabel(d.quarter_start)}${d.flag ? ` (flag: ${d.flag})` : ""}`})))
    ]
  }))}
</div>

```js
const nationalRatio = compare.filter((d) => d.locode === "FR" && d.vessel_type !== "total");
// Data-driven summary: average capture ratio over the latest four comparable quarters
const recentQuarters = d3.sort(new Set(nationalRatio.map((d) => +d.quarter_start))).slice(-4);
const recentRatio = d3.rollup(nationalRatio.filter((d) => recentQuarters.includes(+d.quarter_start)), (v) => d3.mean(v, (d) => d.ratio), (d) => d.vessel_type);
const capture = VESSELS.map((v) => `${VESSEL_LABEL[v].toLowerCase()} ${d3.format(".0%")(recentRatio.get(v))}`).join(", ");
```

<div class="card">
  <h2>How much of the official tonnage does PortWatch capture?</h2>
  <h3>PortWatch quarterly imports ÷ Eurostat inward tonnes, France. 100% = perfect agreement</h3>
  ${legend(VESSELS, pal.vessel)}
  ${resize((width) => Plot.plot({
    width, height: 300, marginLeft: 56,
    color: pal.color,
    y: {grid: true, label: "PortWatch ÷ Eurostat", tickFormat: d3.format(".0%"), zero: true},
    x: {label: null},
    marks: [
      Plot.ruleY([1], {stroke: pal.ink2, strokeDasharray: null}),
      Plot.ruleY([0], {stroke: pal.border}),
      Plot.lineY(nationalRatio, {x: "quarter_start", y: "ratio", stroke: "vessel_type", strokeWidth: 2, curve: "monotone-x"}),
      Plot.dot(nationalRatio, {x: "quarter_start", y: "ratio", fill: "vessel_type", r: 3, stroke: "var(--theme-background)", strokeWidth: 1.5}),
      Plot.tip(nationalRatio, Plot.pointer({x: "quarter_start", y: "ratio",
        title: (d) => `${d3.format(".0%")(d.ratio)}  ${VESSEL_LABEL[d.vessel_type]}\n${quarterLabel(d.quarter_start)}\nPortWatch ${tonnes(d.portwatch_tonnes)} · Eurostat ${tonnes(d.eurostat_tonnes)}`}))
    ]
  }))}
  <p class="muted" style="font-size:13px">Over the last four quarters PortWatch captured: ${capture}. Ro-ro sits near zero because Eurostat counts trucks and trailers on ferries, which PortWatch mostly misses. General cargo runs above 100% because the two sources classify mixed cargo differently.</p>
</div>

```js
// Latest calendar year with a Q4 row, i.e. the last full year both sources cover
const lastYear = d3.max(compare.filter((d) => d.quarter_start.getUTCMonth() === 9), (d) => d.quarter_start.getUTCFullYear());
const portRows = d3.rollups(
  compare.filter((d) => d.locode !== "FR" && d.quarter_start.getUTCFullYear() === lastYear),
  (v) => Object.fromEntries(["total", ...VESSELS].map((t) => {
    const s = v.filter((d) => d.vessel_type === t);
    return [t, d3.sum(s, (d) => d.portwatch_tonnes) / d3.sum(s, (d) => d.eurostat_tonnes)];
  })),
  (d) => d.locode
).map(([locode, r]) => ({locode, ...r}));
```

<div class="card">
  <h2>Agreement by port authority, ${lastYear}</h2>
  <h3>PortWatch terminals rolled up to the authority Eurostat reports (e.g. Fos + Port-de-Bouc → Marseille-Fos)</h3>
  ${Inputs.table(d3.sort(portRows, (d) => d.locode), {
    columns: ["locode", "total", "tanker", "dry_bulk", "container"],
    header: {locode: "Eurostat port", ...VESSEL_LABEL},
    format: Object.fromEntries(["total", ...VESSELS].map((c) => [c, (x) => Number.isFinite(x) ? d3.format(".0%")(x) : "–"])),
    select: false
  })}
</div>
