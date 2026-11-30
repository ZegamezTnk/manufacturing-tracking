# 09: Resources page

**What to build:** The Resources page shows every Material with On Hand, Reserved and Available (a stacked bar), marked Low when Available is under 30% of On Hand and naming any Queued Order it is blocking. Below, consumption per Resource over the last 7 days compares standard and actual totals with Variance, filterable by Resource type.

**Blocked by:** 05 (Complete Step with Actual Consumption)

**Status:** ready-for-agent

- [x] `GET /api/resources/?days=7&type=` returns Materials (on_hand, reserved, available, low, blocked Orders) and per-Resource consumption totals (standard, actual, variance)
- [x] Totals include consumption recorded by both Complete and Cancel within the period
- [x] UI: Material cards with a stacked bar and Low badge; consumption table with a type filter and a vs-standard indicator
