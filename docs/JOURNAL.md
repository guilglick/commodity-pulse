# Journal

One entry per phase: what was built, concepts learned, decisions and why, open questions.
v1 (pipeline + dashboard, deployed 2026-12-08) was built before this journal; see README.md and CLAUDE.md.

## Roadmap

- [x] v1. PortWatch + Eurostat pipeline, quality gate, marts, Observable dashboard, daily deploy
- [x] 1. Restructure to the global "Building a project" principles

v2: daily supply of raw and critical materials (energy first), major metropolitan ports.
- [x] 2. Data sources survey
- [x] 3. Scope and goods families
- [x] 4. Port profiles (`profiles.py`)
- [x] 5. Daily estimate by goods family (`estimate.py`)
- [x] 6. Backtest against published figures (`backtest.py`)
- [x] 7. Dashboard: national supply by goods family, port pages, alerts
- [ ] 8. Trucks (road freight, Calais/Dunkerque ro-ro as a stand-in), parked

v3: a simple overview of maritime inflows into Europe, from PortWatch only (refocused 2026-12-22):
22 coastal EU countries, history from January 2023.
- [x] 9. Survey (Europe-wide sources; see the end of this file)
- [x] 10. Remove the energy supply, port supply, ports map and quarterly pages, and their code
  (kept at the git tag `v2-energy`)
- [x] 11. Europe data: large ArcGIS pages, country list, `country_daily` / `port_weekly` / `kpis`
- [x] 12. Home page: map of port activity in Europe, visual style inspired by eu-power-map
- [x] 13. Country page (the KPIs France has today) and a lighter port page; methodology
- [ ] 14. Check `provisional_days` against the daily raw downloads (analysis from mid-January 2027)

Later, once the overview is in place:
- Goods-family breakdown per EU27 country (national splits from Eurostat energy data)
- LNG flows from GIE ALSI: daily per-terminal data (send-out, inventory, ship unloadings)
  across EU LNG terminals; pins down the LNG family that PortWatch tanker tonnage cannot isolate

Parked from v1: PortWatch chokepoints, seasonality-aware anomalies.

---

## Phase 1: Restructure (2026-12-13)

**Built**
- Merged single-use modules into their only user: `models.py` → `sources/portwatch.py`,
  `reference.py` → `marts.py`; flattened `transforms/marts.py` → `marts.py`. 14 → 10 files.
- Python 3.12 → 3.14; added ruff `PTH`, `TRY`, `D` (Google), `ANN`; dropped `TC`.
- CLAUDE.md: written dependency direction and data contract.

**Concepts**
- *Lazy annotations (PEP 649/749)*: from 3.14, annotations are evaluated only when read, so an
  import used only in type hints costs nothing at runtime. <https://peps.python.org/pep-0749/>

**Decisions**
- Dropped ruff `TC`: under 3.14 it asks to move type-only imports into `if TYPE_CHECKING:` blocks,
  which hurts readability for no runtime gain, and pydantic needs those types at runtime anyway.
- Kept `sources/` as a package (two sources, more planned) and `http.py` separate (shared retries).
- Gold tables rebuilt from the same silver are identical before and after the restructure.

**Open questions**
- Should `schemas.py` hold each source's schema, or should each source own its schema?

---

## Phase 2: Data sources survey (2026-12-13)

**Built**
- No pipeline code. Real responses saved in `tests/fixtures/{dido,comext,eurostat}/`.

**Findings, by source**
- **SDES DiDo "Maritime : transport de marchandises"** (dataset `6870fd6046d2f7597817b8fe`,
  file `89c4e831-27ae-4fe7-8ff7-d6c82fa4a841`, CSV `;`, no key). **Annual, per port (42 ports,
  metropolitan and overseas), by direction, 2000–2025**, in tonnes: crude (`BRUT`), refined
  (`RAFFINE`), liquefied gas (`GAZ_LIQUEFIE`), other liquid bulk, cereals, animal feed, coal,
  ores, fertilisers, other dry bulk, containers, ro-ro. **This is the port-profile source.**
  Released once a year (2025 data in the 2026-08 millesime).
- **SDES DiDo "Conjoncture mensuelle de l'énergie"** (`631b03afb61e5c6479370169`). **Monthly,
  national**: crude imports `QIMP_BRUT1` and refined imports `QIMP_RAFF` (kt; to 2026-09),
  gas imports total and by origin incl. USA and Qatar (to 2026-10), plus a coal file.
  The monthly ground truth for energy, about 1–2 months behind.
- **Eurostat Comext DS-059334** (extra-EU trade by mode of transport, HS6, monthly, by origin
  country). Sea imports work for ores (2601), coal (2701), refined products (2710), up to 2026-09.
  **Crude (2709) and LNG (271111) are confidential for France**: near-zero values.
  Intra-EU trade has no transport mode.
- **Eurostat maritime.** Per port only by cargo type (`mar_go_am_fr` annual, `mar_go_qmc`
  quarterly) and partner country; goods detail (NST 2007, 20 groups) only nationally
  (`mar_mg_am_cwhg`, annual 2008–2025). Superseded by DiDo for profiles.
- **SDES Statinfo ports maritimes** (publication 829). Quarterly, 7 GPM + Calais, cargo
  families only; the CSV is embedded in the page's `data-data` attribute, no API. Not needed.
- **French customs (DGDDI)**. NC8 × country, national only; no port or transport-mode detail
  in open data. Not needed beyond Comext.
- **GIE ALSI** (LNG terminals: Dunkerque, Montoir, Fos Tonkin, Fos Cavaou, Le Havre). Daily
  send-out and inventory per terminal, needs a free API key. Not tested yet.

**What this means for the design**
- 2025 inbound, metropolitan: 209 Mt, of which crude 49, refined 30, LNG 25, ores and coal ~20.
  Marseille, HAROPA, Dunkerque and Nantes-Saint-Nazaire handle about 77%; adding Calais,
  La Rochelle and Bordeaux gives 90%. Energy goes almost only through those ports.
- Profiles split each port's liquid bulk into crude / refined / LNG, and dry bulk into coal /
  ores / cereals / fertilisers. The match with PortWatch vessel types: tanker → crude +
  refined + LNG + other liquid, dry bulk → coal + ores + agri + other.
- A tanker is ambiguous within a port (crude vs products vs LNG). LNG carriers are separate
  ships, but PortWatch counts them as "tanker". GIE ALSI daily send-out would pin LNG down by
  terminal, which is the strongest daily energy signal available.
- Backtest targets: monthly national crude and refined imports (DiDo), and annual per port.

**Concepts**
- *SDMX*: the standard Eurostat uses to describe datasets (dimensions, code lists) and
  serve them. Reading the structure first tells you which filters exist.
  <https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-detailed-guidelines/sdmx2-1>
- *Statistical confidentiality*: when few companies make up a flow (France has a handful of
  refineries and LNG terminals), customs hide the figure to protect business secrets.

**Decisions**
- Port profiles come from DiDo, not Eurostat: same tonnage family, but energy split by product.
- Energy ground truth comes from DiDo monthly energy data, not Comext (confidential).

**Review decisions (2026-12-13)**
- Scope v2: France's **energy** supply arriving **by sea**, at the 7 ports (Marseille, HAROPA,
  Dunkerque, Nantes-Saint-Nazaire, Calais, La Rochelle, Bordeaux).
- GIE ALSI: the owner registers a free key (`CP_GIE_API_KEY` in `.env` and as a GitHub secret).
- Later: rail and road. The structure must take them without a rewrite: a `mode` column
  (`sea` / `rail` / `road`) in the supply tables, goods families shared by all modes, and one
  source module per data provider.

**Open questions**
- Fixtures: commit as is (~520 KB) or trim to small samples first?

---

## Phase 3: Scope and goods families (2026-12-13)

**Built**
- `scope.py`: `Mode` (only `sea` for now), `Family` (crude oil, refined products, LNG, coal,
  plus two residuals), `ENERGY`, `VESSEL_FAMILIES` (tanker → liquid families, dry bulk → coal +
  other) and `PORTS` (7 port authorities with their PortWatch terminals).
- Fixtures trimmed to the 7 ports and recent periods (60 KB), original bytes per line kept.
- 5 tests: terminal ids unique, vessel types valid, every family carried by one vessel type,
  ports present in DiDo, DiDo goods columns add up exactly to the bulk totals.

**Concepts**
- *Residual categories*: `other_liquid_bulk` and `other_dry_bulk` hold what is not tracked,
  so shares per vessel type always sum to 1 and no tonnage silently disappears.

**Decisions**
- `scope.py` is a shared leaf, like `schemas.py`: sources, profiles and the estimate all use it.
- Source codes (DiDo columns, HS codes) stay in their source module, not in `scope.py`.
- `Mode` has only `SEA`: rail and road get a member when their source exists.
- Ores stay inside `other_dry_bulk` for now; splitting them out later only touches `Family`
  and the DiDo mapping.
- The v1 terminal → Eurostat mapping in `marts.py` is unchanged (it keeps Le Havre and Rouen
  separate, as Eurostat does).

**Open questions**
- None blocking. Phase 4 adds the DiDo source and the port profiles.

---

## Phase 4: Port profiles (2026-12-13)

**Built**
- `sources/dido.py`: downloads the latest DiDo port goods CSV and turns it into a long silver
  table `dido_port_goods` (year, port, direction, family, tonnes): 9,240 rows, 2000–2025.
- `profiles.py`: gold `port_profiles`, the share of each family in each vessel type's inbound
  tonnes, per scope port and year.
- `quality.check_dido`: empty table, duplicates, negative tonnes, stale release (> 2 years),
  scope ports missing from the latest year.
- Pipeline: `refresh --source dido` (also part of `all`), check and marts include it.
- 6 tests (34 in all), on the real fixture and small inline frames.

**What the 2025 profiles say (tanker tonnes)**
- Marseille-Fos: crude 54%, refined 21%, LNG 20%. HAROPA: crude 64%, refined 24%.
- Dunkerque: LNG 74%, refined 22%. Nantes-Saint-Nazaire: crude 52%, LNG 41% (Montoir).
- Bordeaux, La Rochelle, Calais: almost only refined products.
- Dry bulk: coal 41% at Calais, 25% at Marseille, 23% at Dunkerque; ~0 elsewhere.

**Concepts**
- *Unpivot (wide → long)*: DiDo has one column per goods type; `unpivot` turns them into rows
  (one per goods type), which is what group-bys and joins need.
  <https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.unpivot.html>
- *Window expressions*: `sum().over(...)` computes a total per group while keeping every row,
  so each family's share is one expression with no extra join.
  <https://docs.pola.rs/user-guide/expressions/window-functions/>

**Decisions**
- Silver keeps every port, both directions, all years; scope filtering happens in `profiles`.
- DiDo is downloaded in full on every run (≈ 300 KB), simpler than tracking releases.
- A share is null (not 0) when the port received nothing by that vessel type: "no data" is
  different from "none of this family".
- Profiles are per year; choosing which year(s) to apply to a given day is phase 5's job.

**Open questions**
- Phase 5: use last year's profile, or an average of the last 2–3 years (more stable,
  slower to follow changes such as a refinery closing)?

---

## Phase 5: Daily estimate by goods family (2026-12-13)

**Built**
- `estimate.py`: `pooled_profiles` (goods mix to apply in a year, from the 3 latest DiDo years
  before it) and `daily_supply` (PortWatch terminals → port, tonnes per vessel type × share).
- Gold `supply_daily`: 121,590 rows, 2019-01-01 → latest PortWatch day, columns `date`, `mode`,
  `locode`, `vessel_type`, `family`, `tonnes_est`, `profile_from`, `profile_to`.
- 4 tests (38 in all): window and no look-ahead, shorter window early on, null share when a
  vessel type was never used, terminals summed per port, out-of-scope ports dropped, no
  tonnage lost in the split.

**First comparison with official monthly imports (DiDo energy, France)**
- Crude oil: the estimate is 67–111% of official imports, mostly 83–91%. Right level and
  direction; a systematic ~15% shortfall (PortWatch tonnage is itself estimated from ship
  draught).
- Refined products: 60–90% of official. Expected to be lower: some refined imports come by
  pipeline, rail and road, or through ports outside the 7.
- LNG: no official monthly series in tonnes yet; GIE ALSI data will be the check.

**Concepts**
- *Look-ahead bias*: using data that was not yet published on the day being estimated makes a
  backtest look better than reality. Profiles only use years before the day's year.
- *Pooling vs averaging shares*: summing tonnes over 3 years then dividing weighs each year by
  its volume, and avoids undefined shares in a year when a port received nothing.

**Decisions**
- 3-year pooled window (owner's choice), constant `PROFILE_YEARS`.
- The day's estimate keeps `vessel_type`, so phase 6 can measure errors by vessel type.
- No ranges (`tonnes_low`/`tonnes_high`) yet: the backtest in phase 6 sizes them.

**Open questions**
- Phase 6: correct the systematic crude shortfall with a calibration factor from the
  backtest, or only show it as an error range?

**Review decisions (2026-12-18)**
- The shortfall is not corrected: the backtest publishes error bands instead (phase 6).
- Phase 6 backtests crude oil and refined products only. LNG waits for GIE ALSI, its own phase.

---

## Phase 6: Backtest against published figures (2026-12-18)

**Built**
- `sources/dido.py`: `parse_oil_imports`, SDES monthly national imports of crude oil
  (`QIMP_BRUT1`) and refined products (`QIMP_RAFF`), thousand tonnes → tonnes. Silver
  `energy_imports` (month, family, tonnes): 1,098 rows, 1981-01 → 2026-09.
- `quality.check_energy_imports`: empty, duplicates, negative tonnes, a family more than 4 months
  behind.
- `backtest.py` (pure), three gold tables:
  - `backtest_monthly`: scope ports' estimate per calendar month vs national official imports.
  - `backtest_annual`: estimate per port and year vs DiDo inbound tonnes (every family, LNG
    and coal included).
  - `backtest_summary`: per family, months, ratio p10/median/p90, MAPE, correlation.
- 11 tests (49 in all): parser on the real fixture (unpublished month dropped), quality
  failures, partial months and years skipped, ports summed, inbound only, null ratio when the
  official figure is 0, band quantiles, empty input.

**Results (93 months, 2019-01 → 2026-09; ratio = estimate / official)**

| Family | p10 | median | p90 | MAPE | corr (all) | corr (2022+) |
|---|---|---|---|---|---|---|
| Crude oil | 0.71 | 0.89 | 1.14 | 15% | 0.61 | 0.48 |
| Refined products | 0.43 | 0.66 | 0.83 | 36% | 0.02 | 0.57 |

- **Crude**: right level, about 11% low. A month can be off by ±25%, mostly timing: a tanker
  that berths on 31 March is counted in March by PortWatch, possibly in April by customs.
- **Refined**: the ratio jumps from ~0.45 (2019–2021) to ~0.73 (2022+). That break is why the
  correlation over the whole period is ~0 while it is 0.57 since 2022. A possible cause is the
  2022 energy crisis (then the February 2023 EU embargo on Russian products), which moved
  supply to long-haul tankers into the big ports. Not verified. Refined imports by pipeline,
  rail and road, or through other ports, are never in the estimate.
- **Per port, annual**: crude at HAROPA 0.89, Marseille 0.80, Nantes 0.61. Refined
  0.77–1.04 at every port. **LNG is low everywhere (0.52–0.67)**: PortWatch's draught-based
  tonnage seems to under-read LNG carriers. GIE ALSI will tell.
- **Profile lag, a real example**: coal at Nantes-Saint-Nazaire (Cordemais power plant)
  fell from 1.2 Mt (2022) to 6 kt (2025). The 3-year pool still gives the port a coal share,
  so the 2025 estimate is 42× the official figure. This is the trade-off chosen in phase 5:
  pooling is stable but slow when a plant closes.

**Concepts**
- *Backtest*: replaying the method on past periods and comparing it with what was later
  published. It only means something if the method used no data from after each period
  (here: profiles from earlier years only).
- *Quantile error bands*: instead of assuming errors are normal, take the empirical 10th and
  90th percentiles of past ratios. For an estimate E, the official figure was between
  E / p90 and E / p10 in 80% of past months.
  <https://docs.pola.rs/api/python/stable/reference/expressions/api/polars.Expr.quantile.html>
- *Correlation on levels vs on changes*: a level shift (a structural break) can hide good
  month-to-month tracking, as with refined products before and after 2022.

**Decisions**
- Only complete months and years are compared. A partial period would look like a shortfall.
- The estimate keeps only the scope ports by sea, and the official figure covers every port and
  mode. The gap is kept as is, not forced to match: it is part of what the bands measure.
- Bands come from all 93 months, measured on the same months they describe (in-sample).
  Good enough for display. A rolling version is possible if the bands are ever used for alerts.
- The gold annual table keeps every family, so the port pages (phase 7) can show the check.

**Open questions**
- Refined bands: measure them on 2022+ only (narrower, closer to today), or on the whole
  period (wider, includes the break)?
- Profile lag: should a port's latest DiDo year weigh more (e.g. when a family falls by more
  than 80% in a year), or keep the 3-year pool and show the lag in the bands?
- `run` stopped on a Eurostat 500 today (transient). Should one source's outage block the
  others, or should each source fail separately?

**Review decisions (2026-12-18)**
- Refined-product bands are measured from 2022-01 only (`backtest.BAND_START`): 57 months,
  ratio p10/median/p90 = 0.59 / 0.73 / 0.84, MAPE 27%. Crude keeps every month.
- Each source refreshes on its own: `refresh` tries every selected source, logs each failure
  with its traceback, and raises `RefreshError` (an `ExceptionGroup`) at the end, naming the
  failed sources. The CLI exits non-zero, so `run` still stops before check and marts. In
  CI, no snapshot is saved and nothing is deployed that day. 1 test (51 in all).
- Profile lag (Nantes coal): keep the 3-year pool. The lag stays visible in the per-port
  check on the dashboard (phase 7).

---

## Phase 7: Dashboard (2026-12-18)

**Review decisions (start of phase)**
- Phase 6 accepted. Profile lag: keep the 3-year pool.
- Alerts on the dashboard only (no GitHub issue yet). Port views on a new page for the 7 port
  authorities; the PortWatch terminal page stays. Goods families get their own palette.

**Built**
- `marts.supply_national`: gold, one row per day and family over the 7 ports, with 7/28-day
  averages, the year-ago value, the anomaly flag and `avg28_official_low/high` (the backtest
  band applied to the 28-day average). `marts.supply_kpis` → `kpis.json["supply"]`: last 7
  settled days per energy family, week-on-week, year-on-year, flag.
- Refactors, no behaviour change: `complete_grid(by=...)`, the anomaly rule moved to
  `_add_anomaly` (ports and families share it), the week comparison to `_week_change`.
- Web: `supply.md` (Energy supply: tiles with alert badges, stacked area by family, unusual-week
  episodes, estimate vs official with bands), `supply-port.md` (Port supply: family mix over
  time, DiDo goods mix per year for tankers and bulk carriers, annual check on a log scale).
  Loaders for the new gold tables; `stackedArea` takes any categorisation (default unchanged).
- Methodology page and README describe v2. 2 tests (53 in all).
- Checked in Chrome (puppeteer-core), light and dark: no console or cell errors on the new
  pages or on Overview, Quarterly check and Port detail.

**Concepts**
- *Episodes from daily flags*: consecutive flagged days merge into one episode (start, end,
  peak z), which reads better than one row per day.
- *Log scale for ratios*: 50% and 200% are equally far from 100%, so under- and
  over-estimates look symmetric. <https://observablehq.com/plot/features/scales#continuous-scales>
- *Colour validation in stacking order*: what matters is which colours touch. The greys of the
  residual families sit between coal and LNG, so green and yellow (too close for protanopes in
  dark mode) never touch.

**Data finding**
- 2–7 December 2026: every family down 50–90% at once, port calls still ~35/day (vs ~50), then a
  714 kt catch-up on 8 December. All four energy tiles show "Unusual week". Ships calling but
  not unloading points to a stoppage at the ports, or to a PortWatch gap in cargo estimates.
  Not verified; later PortWatch revisions will tell.

**Decisions**
- Energy families get violet, aqua, yellow, green; residual families are greys. Aqua and
  yellow also mean container and general cargo on vessel pages: only 8 validated hues exist,
  and the two schemes never share a page.
- The band is applied to the 28-day average, the daily quantity closest to the monthly totals
  it was measured on. Tiles show the 7-day figure without a band (bands were not measured on
  weeks).
- `supply_port.parquet` sums vessel types per port and family in the loader; the 28-day average
  is computed in DuckDB in the browser, like the terminal page.

**Open questions**
- Alerts: once the flags have run for a while, open a GitHub issue from `daily.yml`?
- Phase 8 (road freight) next, or LNG via GIE ALSI first (the LNG estimate is 52–67% of DiDo
  at every port)?

**Review decisions (2026-12-18)**
- Phase 7 committed and deployed.
- GIE ALSI: on hold, the owner decides later. GIE's API page allows reuse with "GIE ALSI" as
  source, but its general terms (art. 4.2) require written consent to republish on a website.

---

## Phase 8: Trucks (2026-12-18), start

**Finding: the planned stand-in does not work**
- 2025 inbound ro-ro goods: Calais 5.07 Mt official (DiDo `RORO_MAR`) vs 0.023 Mt in
  PortWatch (0.5%); Dunkerque 1.46 Mt vs 0.005 Mt (0.4%). PortWatch mostly misses Channel
  ferries, and the Eurotunnel truck shuttles are trains, not ships.
- So Calais/Dunkerque ro-ro from PortWatch cannot stand in for trucks. Phase 8 needs another
  source for road freight.

**Survey of road freight sources (no pipeline code)**
- **Eurostat road freight, annual, by goods (NST 2007) and partner country.** Imports into
  France by road = what every reporting country's trucks unload in France, from three tables:
  `road_go_ia_ugtt` (French trucks, geo=FR), `road_go_ia_lgtt` (foreign trucks loaded in their
  own country, c_unload=FR) and `road_go_cta_gtt` (cross-trade, c_unload=FR). Thousand tonnes,
  2008–2025, 2025 published 2026-11. EU27 + EFTA reporters; the UK no longer reports, so UK
  trucks are missing. Fixtures in `tests/fixtures/eurostat_road/`.
  - 2025: 124 Mt in total (62 foreign own-country, 43 cross-trade, 20 French trucks); sea
    inbound was ~209 Mt. Senders: Spain 22 Mt, Belgium 12, Germany 7.
  - Energy by road is small: refined products (GT07) 1.6 Mt (official refined imports ~34 Mt),
    coal/crude/gas (GT02) 0.3 Mt. Ores and quarrying (GT03) 10.6 Mt.
- **Eurostat quarterly** (`road_go_tq_tott`): totals by type of operation only, no goods or
  partner country. Not useful for imports.
- **SDES road surveys (TRM)**: quarterly, French-registered trucks only (92% of France–Europe
  road freight is foreign trucks). Not useful for imports.
- **Getlink (Eurotunnel) LeShuttle Freight**: monthly truck count in a press release, both
  directions, vehicles not tonnes (~100,000/month; July 2026: 104,032). HTML page, one sentence
  to parse. Fixture `tests/fixtures/getlink/`.
- **Port Boulogne Calais**: annual trucks only (1.71 M in 2025), in a PDF press kit.
- **Daily truck counts**: none open nationally. Permanent counting stations exist, but only
  annual averages (TMJA) and some monthly PDF bulletins are published.

**What this means**
- There is no daily open source for trucks. Road can be an annual layer (by goods and partner
  country), plus at most a monthly Channel truck count.
- For energy, road explains only a small part of the refined-products gap seen in the backtest
  (1.6 Mt out of ~10 Mt per year).

**Concepts**
- *Reporting country = truck registration*: European road statistics come from surveys of
  each country's own trucks, so "what arrives in France by road" has to be rebuilt from every
  country's report. <https://ec.europa.eu/eurostat/cache/metadata/en/road_go_esms.htm>
- *Cross-trade*: a truck registered in country A carrying goods between B and C (e.g. a
  Polish truck from Spain to France).

**Open questions**
- Build the annual road layer (and the monthly Getlink count), or stop road here?

**Review decisions (2026-12-18)**
- Road is parked after the survey: no daily source exists. The owner moves to dashboard work.

---

## Dashboard polish (2026-12-18)

**Built**
- Navigation: top bar with brand and the main pages (active page highlighted), sidebar narrowed
  to 200px and folded by default, previous/next pager removed.
- Ro-ro removed from every vessel list, legend, chart and table (0.5% of tonnes in 2025, and
  PortWatch misses most ferry freight). Totals still include it; the Overview note says so.
- Ports map: sea, neighbouring land and France in three steps, no frame, bubbles up to 48px,
  "name · t/day" labels on the 6 biggest ports (no collisions), a headline figure, and a play
  button that animates the last 52 weeks. Ranking extended to 18 ports.
- Look: white cards with hairline borders on a light page, clearer type hierarchy (40px titles,
  eyebrow labels), pill-shaped filter bars, 90-day sparklines in every stat tile.
- Checked in Chrome, light and dark, every page: no console or cell errors; play/pause and the
  sidebar toggle tested by script.

**Concepts**
- *Overriding a framework's CSS*: Framework hard-codes the sidebar width in several rules, so
  each rule is overridden with the same selector, later in the cascade.
  <https://developer.mozilla.org/en-US/docs/Web/CSS/Cascade>
- *Sparklines*: a word-sized chart with no axes, for the shape of a trend next to its number.

**Decisions**
- Sidebar folded by default via a `sessionStorage` seed, not by hiding it with CSS: the toggle
  button and the ⌘B shortcut keep working as Framework intends.
- Map labels get their own text mark each, so a label can sit just above its own bubble
  whatever its size.

---

## PortWatch rate limiting (2026-12-21)

**What happened**
- Daily run 50847519043 failed: `ArcGIS error 429: Too many requests`. PortWatch's ArcGIS quota
  is **10,000 request units per minute shared by all users** ("Retry after 60 sec"); it stayed
  saturated for over an hour on 2026-12-21 evening.
- ArcGIS returns errors as **HTTP 200 with an `error` body**, so `http.get` never retried them.

**Built**
- `6c10252`: `portwatch._fetch_page` retries transient body codes (429/5xx), backoff 15/30/60/60 s;
  `ArcGISError.code`. Tests in `test_sources.py`.
- `90e9148`: `timeout=300` on that retry. stamina's default total budget (45 s) had cut it to one
  retry (run 50917824154 failed that way).

**In progress (uncommitted): PortWatch failures non-blocking** (owner approved 2026-12-21)
- Design: `pipeline.refresh(s, source, full=False, tolerate: frozenset[Source] | set = ...)` returns
  the list of tolerated sources that failed; it raises `RefreshError` (with all errors) only when a
  non-tolerated source fails. `cli.run` passes `tolerate={Source.PORTWATCH}`, prints a warning,
  and when `GITHUB_ACTIONS` is set prints `::warning title=Stale source::...` so a green run
  shows it. `cli refresh` stays strict. Safety net: `quality.check_portwatch` fails when
  PortWatch is >10 days behind (normal lag ~7 days).
- Done: the two tests at the end of `tests/test_pipeline.py` (fail until implemented).
- To do: implement in `pipeline.py` + `cli.py`, run ruff/mypy/pytest, add a CLAUDE.md line
  ("`run` tolerates PortWatch failures"), ask before commit/push, then a manual daily run once
  PortWatch answers (`ISO3='FRA'` `returnCountOnly` query returns a count, not 429).

---

## Phase 9: Europe survey (2026-12-21), start

**Findings so far**
- **No per-port goods detail anywhere in Eurostat.** `mar_go_am_<cc>` (annual, per port),
  `mar_go_qmc` (quarterly, main ports), `mar_mg_am_pwhc` (top 20 ports) and `mar_mg_am_cwhc`
  (country) all stop at 5 cargo types (LBK, DBK, LCNT, RO, OTH). `mar_mg_am_cwhg` has NST 2007
  goods nationally, but GT02 lumps coal + crude + natural gas. DiDo (France) has no EU equivalent.
- **Product detail exists per country per month** in energy statistics, EU27, 2008 → 2026-10/11:
  `nrg_ti_oilm` (crude `O4100_TOT`, oil products `O4600`, kt, by partner), `nrg_ti_gasm`
  (LNG `G3200`, million m3; LNG is all seaborne), `nrg_cb_sffm` (coal supply, not tested).
  Only FI crude is confidential (`C`). Fixtures: `tests/fixtures/eurostat_energy/` (June 2025).
- **Transit**: crude landed at Rotterdam/Trieste/Wilhelmshaven goes on by pipeline to DE/AT/CZ,
  so port tonnage ≠ national supply. Country backtests will be noisy; the EU27 total is cleaner
  (but intra-EU shipments count again as inbound).
- PortWatch port counts (partial, quota hit): GBR 80, NOR 56, TUR 38, NLD 9 (hubs grouped);
  FRA 32 ports / 93k daily rows today. EU27 estimate: a few hundred ports, ~1-1.5M rows.

**Phase 12 approach (owner confirmed 2026-12-21: per-country breakdown)**: split tanker tonnes into crude/products/LNG per *country*,
pooled over the 3 previous years (no look-ahead); France keeps its per-port DiDo split.
LNG m3 → t at roughly 1 t per 1,360 m3 of gas.

**Still to do**
- PortWatch port counts for every EU27 coastal country (one `returnCountOnly` query each, with
  pauses; never while the daily job runs) and LOCODE coverage (PortWatch ports with LOCODE vs
  Eurostat `rep_mar` codes, from `mar_go_qmc` structure: 890 codes).
- Test `nrg_cb_sffm` (coal) and the LNG unit conversion; journal entry with decisions.

**Decision (2026-12-22): add GIE ALSI for LNG**
- The owner has a GIE ALSI API key. It lives in `.env` as `CP_GIE_API_KEY` (already in
  `.env.example`) and must be added as the GitHub secret `CP_GIE_API_KEY` for the daily job.
- Use: daily LNG flows per terminal (France: Dunkerque, Montoir, Fos Tonkin, Fos Cavaou, Le Havre;
  then every EU27 terminal), as the LNG signal and as a check on the LNG estimate (52–67% of DiDo).
- Before building: survey the API (endpoints, fields, history, rate limits) and save real
  responses as fixtures.
- **Open: republication rights.** GIE's general terms (art. 4.2) require written consent to
  republish on a website. Options: ask GIE for consent, or show only derived figures. To settle
  before the data goes on the public site.

---

## Phase 10: Back to one simple overview (2026-12-22)

**Built**
- Removed the energy supply, port supply, ports map and quarterly check pages, with the code only
  they used: `dido`, `eurostat`, `profiles`, `estimate`, `backtest`, `scope`. Everything is at the
  git tag `v2-energy`.
- PortWatch is the only source, so `pipeline.refresh` lost its multi-source machinery (`Source`,
  `RefreshError`) and the one-module `sources/` package became `portwatch.py`.
- Checked: the France tables and KPIs rebuilt from the same silver data are identical to before.

**Concepts**
- *Git tag*: a name for one commit. Deleted code stays readable
  (`git show v2-energy:src/commodity_pulse/estimate.py`), so none has to be kept "just in case".
  <https://git-scm.com/book/en/v2/Git-Basics-Tagging>

**Decisions**
- Deleted rather than hidden: hidden pages would still cost a daily download and maintenance.
- The unfinished "PortWatch failures non-blocking" work (2026-12-21) is dropped. It let the other
  sources publish when PortWatch was down; with one source, a failed run simply leaves the site
  already online untouched.

**Open questions**
- Do larger ArcGIS pages work (`resultType=standard`, advertised up to 32,000 rows)? Europe is an
  estimated 1-1.5M rows, against 1,000 per page today. The quota was full on 2026-12-22.

---

## Phase 11: Europe data (2026-12-23)

**Built**
- `portwatch.py` asks for 32,000 rows per page (`resultType=standard`) and pages by `ObjectId`
  instead of by offset. `settings.countries` lists the 22 coastal EU countries.
- Three gold tables replace the France ones: `country_daily` (per country and vessel type, plus an
  `EUR` total), `port_weekly` (7-day windows ending on the last settled day) and `kpis.json`
  (`last7[iso3][vessel_type]`).
- `quality` also fails when a country has no rows on the latest day.

**Checked on real data** (in a scratch folder; the local `data/` still holds the France tables)
- Full refresh: 453,224 rows, 313 ports, 86 s, including 3 rate-limit retries. The row count equals
  the server's own count, and every port has a row for every day.
- Incremental run on top of it: 4,695 rows, 2 s.
- Late revisions: against the 2026-12-18 France download, days older than a quarter moved by 0.01 to
  0.03% of tonnes. The 14-day lookback is enough.

**Concepts**
- *Keyset pagination*: ask for "rows after the last id seen" rather than "skip N rows". Each page
  costs the same however deep it is, and new rows cannot shift the pages.
  <https://use-the-index-luke.com/no-offset>

**Decisions**
- Do not push before phases 12 and 13: the current pages still read `france_daily` and `port_daily`,
  which no longer exist, so the site build would fail.
- The first daily run after the push must be started by hand with `full` ticked. The CI snapshot is
  France-only with an older `ports` schema, and an incremental run on it stops with a `ShapeError`
  (tested; nothing is published).

**Open questions**
- France fell to about 60 kt/day on 2-7 December 2026 (usually about 350), at every large port, with
  ship calls down about 40%, then rebounded. It is in PortWatch itself. A strike would fit, but this
  is not verified. It makes France's week-on-week change +171%, so a percentage alone can mislead.

---

## Phase 12: Home page (2026-12-23)

**Built**
- Loaders `country_daily` and `port_weekly` replace the France ones. The home page reads the `EUR`
  total for its headline, tiles and charts.
- Port map (`charts.portMap`): one bubble per port for the last settled week, area = tonnes, colour =
  the vessel type that unloaded most. Look borrowed from eu-power-map: quiet land, ringed circles,
  floating legend.
- Country ranking: tonnes by vessel type, 90-day trend and year-on-year change for the 22 countries.
- Filter box no longer turns into an oval on phones.

**Checked**
- The ports of the map and its table add up to the 29.6 Mt headline; each country's total equals the
  sum of its ports. No console errors in light, dark and phone views.

**Concepts**
- *Map projection*: the rule that flattens the globe. This one (conic conformal) keeps local shapes
  right and suits mid-latitude regions wider than tall, like Europe.
  <https://observablehq.com/plot/features/projections>

**Decisions**
- 11 ports in the Canaries, Madeira and the Azores are not drawn (framing them would shrink the
  mainland). A note gives their tonnes and the table lists them.
- The trend sits next to the year-on-year change because a week of a small country swings a lot
  (Bulgaria +275%); the week-on-week change is only in the table.

**Open questions**
- The port page still reads `port_daily`, so the full site build fails until phase 13.
- Clicking a bubble should open the port (or country) page once phase 13 has rewritten them.

---

## Phase 13: Country and port pages (2026-12-23)

**Built**
- Port page on `port_weekly`, for all 313 ports: weekly bars by vessel type, port calls, key figures.
- Country page: what France had (headline, vessel tiles, daily chart, year against year), for each of
  the 22 countries, plus its 10 main ports of the week.
- `charts.js` holds the blocks the overview and the country page share, so each exists once.
- Links: map bubbles and the ports table open the port page, the ranking opens the country page.
- Methodology page and README describe Europe.

**Checked**
- Le Havre's figures recomputed separately from `port_weekly`; country totals equal the sum of their ports.
- The overview looked the same before and after moving its blocks to `charts.js` (screenshots compared).

**Concepts**
- *Reactive cells*: each code block of a Framework page reruns when a value it uses changes, so
  picking another country refreshes the queries and charts without any event code.
  <https://observablehq.com/framework/reactivity>

**Decisions**
- The port page is weekly only: a single port gets few ships, so its daily series is mostly noise.
  The "unusual week" signal went with it.
- On a touch screen a tap on the map shows the tooltip and does not open the port page; the table
  below has the links.

**Open questions**
- `provisional_days` (3) was chosen for France. Is it right for the other countries?

---

## Phase 14: How long do figures take to settle? (2026-12-23), start

**Found** (French downloads of 8 and 18 December, compared with 23 December)
- We believed the newest ~3 days arrive far too low and are then revised up. This is **not what the data
  shows**: 2-4 December looked low on 8 December and are still as low. It was the start of the real dip of
  2-7 December, taken for missing data.
- Port calls did not change at all. Tonnes did, in both directions: single days were off by up to 57%
  on 8 December and 14% on 18 December. In tonnes, the largest changes were on days 4
  and 6 days old in the first download, and on the newest day in the second: no clear pattern yet.
- 7-day total against its value today: +1.6% and +2.8% with no cut-off, -1.0% and +2.7% with 3 days.
  The cut-off brings little here, but two downloads of one country prove nothing for the 22.

**Built**
- The daily job keeps each raw download for 90 days (artifact `portwatch-raw`).
- The site, README and CLAUDE.md no longer say that the newest days arrive too low.

**To do**
- With about 14 daily downloads (mid-January 2027): the 7-day error per country for cut-offs of 0 to 7 days,
  then choose `provisional_days`.
