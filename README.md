# edgarval — SEC EDGAR → live-formula comps & DCF

Pull XBRL financials straight from SEC EDGAR, normalize them, and generate a
formatted Excel workbook with a **trading-comparables analysis and a
discounted-cash-flow valuation built from live formulas — not pasted
values**. Type a ticker in the browser or the CLI; get an auditable model.

**Highlights**

- **Live Excel model, not a report** — every computed cell is a formula
  (`=Comps!H5/Comps!J5`); change one input and the whole workbook
  recalculates. Industry font grammar (blue input / black formula / green
  cross-sheet link) and a per-figure XBRL audit trail (tag / accession /
  filing date) in cell comments.
- **The hard XBRL problems, handled** — recency-aware tag normalization
  (skips tags a company stopped maintaining), deduplication of restated
  figures, and correct LTM (trailing-twelve-month) construction across
  fiscal-year boundaries, each with confidence flags and no silent guessing.
- **Full valuation stack** — comps (EV bridge, three multiples, peer
  medians), DCF (CAPM WACC, dual terminal methods × 5/7/10-yr horizons,
  2-D sensitivity grids), a linked 3-statement model with the
  interest↔debt↔cash circularity solved by Excel iterative calc, plus
  automatic peer selection and calendarization.
- **Verified, not vibes** — pure-Python engines mirror every Excel formula
  and are covered by **118 tests that never touch the network** (committed
  JSON fixtures); the balance sheet is proven to balance every year.
- **Zero-dependency web UI** — `python -m edgarval serve` (stdlib
  `http.server`, no framework).

Domain notes and the deliberate non-goals (LTM-only multiples, no
auto-EBITDA-scrubbing, financial-issuer exclusion) are documented below.

## Architecture

XBRL filings flow through a normalization layer into three valuation
engines, then into the Excel writer. **Market data (prices/share counts)
bypasses normalization** — it has no XBRL tags to resolve — and feeds the
Comps and DCF engines directly (the 3-statement engine uses none).

```mermaid
flowchart TD
    EDGAR["SEC EDGAR XBRL<br/>raw financials, filings"]
    MKT["Market data feed<br/>live / manual prices, share counts"]

    subgraph NORM ["Normalization layer — confidence-flagged, never guesses"]
      direction LR
      N1["tag resolution<br/>(recency-aware)"] --> N2["dedup<br/>(as-reported / restated)"] --> N3["period classify<br/>+ LTM build"]
    end

    EDGAR --> NORM
    NORM --> COMPS["Comps engine<br/>EV bridge, multiples, medians,<br/>peer-select, calendarize"]
    NORM --> DCF["DCF engine<br/>UFCF, WACC, terminal, sensitivity"]
    NORM --> TS["3-statement engine<br/>IS / BS / CF, iterative circularity"]

    MKT -. prices .-> COMPS
    MKT -. prices .-> DCF

    COMPS --> XL["Excel writer<br/>live formulas, audit trail"]
    DCF --> XL
    TS --> XL

    ENTRY["Web UI / CLI · service.py"] -. orchestrates .-> EDGAR

    classDef src fill:#eef2f7,stroke:#cbd5e1,color:#1f2937;
    classDef proc fill:#e6f7f4,stroke:#14b8a6,color:#0f766e;
    classDef mkt fill:#fdf1e0,stroke:#f59e0b,color:#8a4b06;
    class EDGAR,ENTRY src;
    class MKT mkt;
    class N1,N2,N3,COMPS,DCF,TS,XL proc;
```

| Layer | Modules |
|---|---|
| Data sources | `client.py`, `facts.py`, `tickers.py`, `marketdata.py` |
| Normalization | `resolve.py`, `dedup.py`, `periods.py`, `ltm.py`, `normalize.py`, `guards.py` |
| Engines | `comps.py` · `peers.py` · `calendarize.py`, `dcf.py`, `threestatement.py` |
| Excel writer | `workbook.py` |
| Entry points | `service.py`, `webapp.py`, `__main__.py` |

## Install

```bash
pip install requests pandas openpyxl pytest
```

`openpyxl` is only needed from Phase 2 on.

## SEC User-Agent (required)

SEC rejects requests without a descriptive `User-Agent` carrying a real
name and email. There is **no default** — supply one of:

- `--user-agent "Name <email>"` on the CLI, or
- environment variable `EDGARVAL_USER_AGENT`, or
- a local `edgarval.config.json` with `{"user_agent": "Name <email>"}`
  (gitignored).

## Web UI (easiest way in)

```bash
python -m edgarval serve
```

Open http://127.0.0.1:8000, type a ticker (and a share price for the DCF),
optionally list peers, tick DCF / 3-statement / calendarize / auto-peers,
and hit **Run**. You get the LTM financials, a DCF (both terminal methods
across 5/7/10-year horizons), a peer comps table, and a 3-statement
projection rendered in the browser — plus a one-click download of the live
Excel workbook. No web framework, no new dependencies (stdlib http.server).

The browser shows *computed* numbers (via the Python engines); the
downloaded `.xlsx` is the live-formula model you edit in Excel.

## Usage (CLI, Phase 1)

```bash
python -m edgarval fetch AAPL --out aapl.csv
```

Produces a tidy CSV of normalized line items — one row per (concept,
period) — with the full audit trail: the XBRL tag used, anchoring
accession number and filing date, plus `derived` and `confidence` flags.

Options: `--prefer as_reported|restated` (dedup policy, default
`as_reported`), `--no-cache`.

### Comps workbook (Phase 2)

```bash
python -m edgarval comps --target AAPL --peers MSFT,GOOGL,NVDA \
  --price AAPL=212 --price MSFT=505 --price GOOGL=185 --price NVDA=118 \
  --out aapl_comps.xlsx
```

Writes a **live-formula** Excel workbook (Inputs / Data / Comps sheets):
every computed cell is a formula, so editing a share price on the blue
Inputs sheet recalculates every EV, multiple, and the target's implied
valuation. Share prices come from a pluggable market-data provider
(`--price TICKER=PRICE`, repeatable, or `--prices file.json`); unsupplied
prices are left as blank blue input cells. `--keep-sti` stops short-term
investments being subtracted in the EV bridge (default: subtract).

Font grammar: blue = input, black = same-sheet formula, green =
cross-sheet link. Data-sheet figures carry a cell comment with their XBRL
tag / accession / filing date (the audit trail).

### DCF (Phase 3)

```bash
# standalone DCF for one target
python -m edgarval dcf --target AAPL --price 212 --out aapl_dcf.xlsx

# or fold DCF + Sensitivity into the comps workbook
python -m edgarval comps --target AAPL --peers MSFT,GOOGL,NVDA \
  --price AAPL=212 --price MSFT=505 ... --dcf --out aapl_full.xlsx
```

Adds **DCF** and **Sensitivity** sheets (all live formulas):

- **WACC build** — CAPM cost of equity, market-value E/D weights, after-tax
  cost of debt.
- **Projection** — 10-year UFCF = EBIT·(1−t) + D&A − CapEx − ΔNWC, drivers
  seeded from LTM ratios (all editable blue inputs), mid-year discounting
  (toggle).
- **Dual terminal methods, three horizons** — implied share price under
  *both* perpetuity-growth and exit-multiple, for 5/7/10-year windows, each
  with its cross-check (implied exit multiple / implied g).
- **Two 2-D sensitivity grids** (5-yr horizon) — WACC × terminal g and
  WACC × exit multiple, each cell a closed-form `SUMPRODUCT` so the grid
  recalculates live as WACC/g/assumptions change.

Tax rate is derived from LTM `tax_expense / pretax_income` (editable,
flagged if outside 0–35%). WACC weights need a current `--price`.

### Linked 3-statement model (Phase 4)

```bash
python -m edgarval dcf --target AAPL --price 212 --three-statement --out aapl_model.xlsx
# or add --three-statement to the comps command
```

Adds a **Model** sheet: a linked income statement / balance sheet / cash
flow that articulates — net income rolls into retained earnings, the cash
flow's ending cash is the balance-sheet cash, and **the balance sheet
balances every year** (there's a live "balance check" row that should read
0). The opening balance sheet links to the Data sheet; projected drivers
are editable Inputs seeded from LTM ratios.

The model is genuinely **circular** — interest is charged on *average*
debt and cash, so interest → debt/cash balances → cash flow → net income →
interest. The workbook ships with **iterative calculation enabled**
(`wb.calculation.iterate = True`) so Excel resolves the loop; a revolver
plugs to a minimum-cash assumption. Simplifications (blended term debt +
revolver, non-core BS buckets held flat, all non-current assets rolled as
one PP&E block) are documented in `threestatement.py` and never break the
balance-sheet identity.

## What it does

- **Tag normalization** — walks a priority-ordered candidate list per
  concept and takes the highest-priority tag with *current* coverage
  (recency-aware: a top tag the company stopped maintaining is skipped for
  a fresher lower-priority one, flagged MEDIUM). Never silently merges two
  tags. Also emits a staleness warning when an LTM's as-of date lags the
  latest filing by more than a quarter.
- **Deduplication** — collapses the many copies EDGAR returns per figure,
  keeping the as-reported (earliest) or restated (latest) value.
- **LTM** — trailing twelve months via `FY + current_stub − prior_stub`,
  with a discrete-quarter fallback; returns `None` + reason rather than a
  silent approximation when it can't resolve.
- **Derivations** — gross profit, operating income, total debt, and
  always-derived EBITDA (operating income + cash-flow D&A), each flagged.

## Non-goals / limitations (v1)

- **LTM multiples only — no forward/consensus estimates.** Forward
  multiples are built on analyst forecasts sold by Bloomberg / FactSet /
  Capital IQ and are not freely available. This tool reports trailing
  (last-twelve-month) figures only.
- **No automatic EBITDA scrubbing.** Adjusting for one-time items needs
  footnote judgment; the tool surfaces figures as reported and never
  auto-adjusts.
- **us-gaap only.** Foreign filers reporting under `ifrs-full` are
  detected and refused rather than mis-tagged.
- **No financial institutions.** Banks/insurers (SIC 6000–6799) can't be
  valued with EV/EBITDA or a standard unlevered DCF; the tool refuses.
- **Pre-2009 data is unavailable** — XBRL tagging phased in around then.
- **Peer selection is advisory** — the tool proposes a set; you override it.

### Optional extensions (Phase 4)

**Automatic peer selection** — propose peers from SIC code + size band +
margin similarity instead of naming them:

```bash
python -m edgarval comps --target DELL --auto-peers --size-band 6 \
  --max-candidates 30 --out dell.xlsx
```

The tool lists filers in the target's SIC (via browse-edgar), evaluates
their LTM revenue and EBIT margin, drops financials and *stale/defunct
entities* (data ending long before the target's), and ranks the rest by
combined size + margin distance. It only ever *proposes* — override with
`--peers` at any time. Note: browse-edgar lists by CIK (oldest first), so
mega-caps like Apple have few in-band peers and you may need a larger
`--size-band` / `--max-candidates`.

**Calendarization** — align peers with different fiscal year-ends onto a
common reference date (the latest LTM-end in the set), so a current EV
isn't paired with an LTM that ended months ago:

```bash
python -m edgarval comps --target AAPL --peers MSFT,GOOGL --calendarize ... --out x.xlsx
```

Adds a **Calendar** sheet that rolls each LTM flow to the reference date at
its latest-quarter run-rate (`LTM + (quarter/quarter_days) × (ref − end)`),
as live formulas; the Comps multiples then use the calendarized figures. A
company with no standalone quarter (only YTD stubs) is left unadjusted
rather than extrapolated.

## Tests

```bash
python -m pytest
```

No test touches the network — everything runs against committed JSON
fixtures. LTM and period-classification logic is tested first, in
`tests/test_periods.py` and `tests/test_ltm.py`.
