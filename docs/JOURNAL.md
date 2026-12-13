# Journal

One entry per phase: what was built, concepts learned, decisions and why, open questions.
v1 (pipeline + dashboard, deployed 2026-12-08) was built before this journal; see README.md and CLAUDE.md.

## Roadmap

- [x] v1. PortWatch + Eurostat pipeline, quality gate, marts, Observable dashboard, daily deploy
- [x] 1. Restructure to the global "Building a project" principles
- [ ] 2. Revision analysis to tune `provisional_days`
- [ ] 3. PortWatch chokepoints (Suez/Hormuz transits)
- [ ] 4. Eurostat Comext (HS products × partner country × sea transport)
- [ ] 5. Seasonality-aware anomalies
- [ ] 6. Alerting (GitHub issue on unusual weeks)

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
