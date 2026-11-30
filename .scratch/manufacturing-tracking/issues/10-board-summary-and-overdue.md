# 10: Board summary and overdue markers

**What to build:** Above the Production Board, summary tiles show Pending, In Production, On Hold, Overdue and Completed in the last 7 days. Orders past their Due Date and not Completed show an Overdue badge on board cards and in the Orders table.

**Blocked by:** 03 (Production Board and Start within Capacity)

**Status:** ready-for-agent

- [x] `GET /api/summary/` returns counts per Order Status, the overdue count, and Completed in the last 7 days
- [x] Overdue means the Due Date is before today and the status is not Completed or Cancelled; Orders without a Due Date are never overdue
- [x] Board and list responses carry an `overdue` flag; the UI shows the badge and the summary tiles
