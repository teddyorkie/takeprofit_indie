# ICT Killzones Toolkit — Modular Indie v5 Walkthrough

This folder is a **1-to-1 modular breakdown** of the TakeProfit Indie v5 port of LuxAlgo's *ICT Killzones Toolkit* (CC BY-NC-SA 4.0).

> **Note for TakeProfit deployment:** TakeProfit's Indie editor executes indicators from a **single `.py` file**. This multi-file layout is organized by feature class purely so developers can read, study, and reason about each ICT concept independently without scrolling through an 800-line monolith.

---

## File Map & Recommended Reading Order

| Order | File | Lines | Responsibility |
| :---: | :--- | :---: | :--- |
| 1 | [`main.py`](./main.py) | 129 | Entry point (`@indicator`, 35 `@param.*` inputs, `pre_calc()`, and the 8-step `calc()` pipeline) |
| 2 | [`drawings.py`](./drawings.py) | 96 | Shared colour `Palette`, placeholder drawing factories, `fmt_price()`, and `draw_zone()` |
| 3 | [`killzones.py`](./killzones.py) | 230 | `Kz` state holder + `KillzoneManager` (Asian, London, NY AM, NY PM boxes, lines, mean, KZO, sweeps) |
| 4 | [`open_price.py`](./open_price.py) | 73 | `OpenPriceManager` (Day / Week / Month opening price line and `DO`/`WO`/`MO` label) |
| 5 | [`order_blocks.py`](./order_blocks.py) | 288 | `Ob` state holder + `OrderBlockManager` (swing detection, OB creation, mitigation, Breaker Block flips) |
| 6 | [`market_structure.py`](./market_structure.py) | 120 | `Mss` state holder + `MarketStructureManager` (pivot-based `CHoCH` detection inside killzones) |
| 7 | [`fair_value_gaps.py`](./fair_value_gaps.py) | 115 | `Fvg` state holder + `FairValueGapManager` (ATR-filtered 3-candle Bull/Bear FVG zones & mitigation) |

---

## Architecture & Execution Flow

### Module Dependencies

```mermaid
flowchart TD
    M["main.py (MainContext orchestrator)"]
    D["drawings.py (Palette + helpers)"]
    KZ["killzones.py (KillzoneManager)"]
    OP["open_price.py (OpenPriceManager)"]
    OB["order_blocks.py (OrderBlockManager)"]
    MS["market_structure.py (MarketStructureManager)"]
    FV["fair_value_gaps.py (FairValueGapManager)"]

    M --> KZ
    M --> OP
    M --> OB
    M --> MS
    M --> FV
    KZ --> D
    OP --> D
    OB --> D
    MS --> D
    FV --> D
```

### Per-Bar Pipeline (`Main.calc`)

```mermaid
flowchart TD
    A["calc() invoked on every bar / tick"] --> B["Run Atr, Highest, Lowest, PivotHighLow unconditionally"]
    B --> C{"self.is_closed_bar?"}
    C -- "False (intrabar tick)" --> Z["return (do not mutate state)"]
    C -- "True" --> D["ensure_schedules() once + check timeframe <= max_tf"]
    D --> E["KillzoneManager.step() -> (in_kz, kz_start)"]
    E --> F["OpenPriceManager.step() (if Day/Week/Month open enabled)"]
    F --> G["OrderBlockManager.update_swings() + step()"]
    G --> H["MarketStructureManager.step()"]
    H --> I["FairValueGapManager.step()"]
```

---

## Module-by-Module Guide

### 1. [`main.py`](./main.py) — Thin Orchestrator
- Declares `# indie:lang_version = 5`, `@indicator('ICT Killzones Toolkit', overlay_main_pane=True)`, and all 35 `@param.*` inputs.
- In class-based Indie (`class Main(MainContext)`), `@param.*` values are passed into `calc(self, ...)`, **not** `__init__(self)`.
- `pre_calc()` calls `.request_size(600)` on `open`, `high`, `low`, `close`, and `time` so lookback loops in `order_blocks.py` can inspect up to 500+ bars of history (equivalent to Pine's `max_bars_back = 500`).

### 2. [`drawings.py`](./drawings.py) — Colours & Shared Drawing Helpers
- **`Palette` / `default_palette()`**: Centralizes all 13 editable colours (killzones, gray open line, Bull/Bear OB, BB, FVG, MSS).
- **`new_rect()`, `new_line()`, `new_label()`**: Placeholder factories initialized at `(0.0, nan)`. They keep dataclass fields strictly typed (avoiding `None`/`Optional` issues in Indie's static compiler) while remaining invisible until `ctx.chart.draw(...)` is called.
- **`draw_zone(...)`**: Updates a borderless 20%-alpha `Rectangle` and optional centred `LabelAbs` in one call (shared by OB, BB, and FVG).

### 3. [`killzones.py`](./killzones.py) — Killzone Sessions
- Parses `"HHMM-HHMM"` session strings into timezone-aware `indie.schedule.Schedule` objects (`ScheduleRule` natively supports overnight ranges such as Asian `2000-0000`).
- For each of the 4 sessions (`Asian`, `London`, `New York AM`, `New York PM`), `_step_one()` runs three phases:
  1. **Session start (`active and not kz.was_in`)**: Snapshots `t0`, `top`, `btm`, `o_px`, and allocates fresh `Rectangle`, `LineSegment`, and `LabelAbs` handles.
  2. **During session (`active`)**: Expands `top`/`btm` with current bar high/low, stretches shapes rightwards to `t`, and keeps the session title centred along `top`.
  3. **Post-session extension (`not active and extend_lines and not any_kz`)**: Extends `ln_t` rightwards until swept (`high >= top`), `ln_b` until swept (`low <= btm`), and `ln_m` continuously during gaps between sessions.
- Returns `(in_kz, kz_start)` so downstream ICT structures know when a killzone is active or just started.

### 4. [`open_price.py`](./open_price.py) — Day / Week / Month Open Price
- Computes an integer bucket `_period_id(t, mode)` for UTC Day, Monday-based Week, or `year * 12 + month`.
- Whenever the period changes, erases the previous open label (`ctx.chart.erase(self.dwm_lb)`), creates a new dotted gray `LineSegment` and `DO`/`WO`/`MO` label at `open[0]`, and stretches them rightwards across the period.

### 5. [`order_blocks.py`](./order_blocks.py) — Swings, Order Blocks & Breaker Blocks
- **Swing detection (`update_swings`)**: Uses `Highest(high, swing_len)` and `Lowest(low, swing_len)` to flip `os` between `0` (swing high) and `1` (swing low), recording `(top_y, top_i)` and `(btm_y, btm_i)` at `bar_index - swing_len`.
- **OB creation (`step`)**: On `kz_start`, sets `sb_i = bar_index` so only swings formed inside the current killzone qualify. When `close[1]` breaks `top_y` (or `btm_y`), walks back from `k = 1` to the swing bar to locate the extreme candle (`_omin` for bullish OB, `_omax` for bearish OB) and inserts a new `Ob` at index `0`.
- **Mitigation & Breaker flip (`_update_side`)**:
  - While unbroken (`not ob.broken`), extends `ob.box` and checks if `min(px, o1) < ob.btm` (bull) or `max(px, o1) > ob.top` (bear), where `px` is `close[1]` or wick depending on `mit_price`.
  - When broken, freezes (or erases if `remove_mit=True`) the OB and—if `show_bb=True`—starts a **Breaker Block** (`bb_box`) from `t1` onward, optionally drawing `bb_outline` over the original OB span.
  - During the breaker phase (`ob.broken`), extends `bb_box` until price breaks back across the opposite edge (`px2 > ob.top` for bull BB; `px2 < ob.btm` for bear BB).

### 6. [`market_structure.py`](./market_structure.py) — Market Structure Shifts (`CHoCH`)
- Tracks confirmed `PivotHighLow` levels (`pp_h`, `pp_l`) and their pivot timestamps (`ctx.time[mss_len]`).
- Resets pivots, `shift = 0`, and shift lists whenever outside killzones (`not in_kz`).
- Inside killzones, when `close[1]` closes above `pp_h` (with `shift` in `{-1, 0}`) or below `pp_l` (with `shift` in `{1, 0}`), draws a horizontal `LineSegment` from the pivot bar to `t1` with a `'CHoCH'` label, applying `'First'` / `'Last'` / `'All'` rules.

### 7. [`fair_value_gaps.py`](./fair_value_gaps.py) — Fair Value Gaps (`FVG`)
- Inside a killzone, inspects the 3-candle window (`[2]`, `[1]`, `[0]`) against `atr_thresh = Atr(144) * fvg_width`:
  - **Bullish FVG**: `(low[0] - high[2]) > atr_thresh`, `close[1] > high[2]`, and no adjacent single-bar gaps (`bull_g0`, `bull_g1`).
  - **Bearish FVG**: `(low[2] - high[0]) > atr_thresh`, `close[1] < low[2]`, and no adjacent single-bar gaps (`bear_g0`, `bear_g1`).
- Extends live FVG zones rightwards until `low[0] < fb.btm` (bull) or `high[0] > fa.top` (bear), erasing mitigated gaps when `fvg_remove=True`.

---

## Key Indie v5 Idioms & Caveats

1. **Algorithms must run unconditionally**: `Atr.new`, `Highest.new`, `Lowest.new`, and `PivotHighLow.new` are called at the top of `Main.calc()` *before* `if not self.is_closed_bar: return`. Skipping them on some ticks would desynchronize Indie's internal series buffers.
2. **Closed-bar state guard (`if not self.is_closed_bar: return`)**: Indie automatically rolls back `Var` and `MutSeries` containers during live intrabar ticks, but **not** plain Python `list`s or `@dataclass` fields. Advancing state only on closed bars keeps realtime behavior deterministic.
3. **Why this drawing-based script shows a warning in TakeProfit Bar Replay**:
   `calc()` returns no `@plot.*` series and draws exclusively via mutable `ctx.chart.draw(...)` and `ctx.chart.erase(...)` calls (`point_a`/`point_b` are updated on future bars, and mitigated zones are erased). Because TakeProfit's Bar Replay only exposes the final state of `chart` drawings by time rather than per-bar snapshots, Replay warns: *"Replay shows this indicator's final values by time, not the values it had at that moment."*
