# 03: Production Board and Start within Capacity

**What to build:** The Production Board shows, per Step, In Progress and Queued Orders and the Capacity in use (e.g. 2 / 3, the bar turns orange when full). An operator can Start a Queued Order. Start is refused when the Step is at Capacity, and the reason is shown on the card before clicking. The board polls every 5 seconds and refetches after every action.

**Blocked by:** 02 (Create and release Orders)

**Status:** ready-for-agent

- [x] `GET /api/board/?product=` returns per Step: capacity, in-use count, In Progress Orders with started-at, Queued Orders with `can_start` and `blocked_reason`
- [x] `POST /api/orders/{id}/start` moves Queued to In Progress and writes a Started Order Event
- [x] Start at full Capacity returns `409 capacity_full`; Start on a non-Queued Order returns `409 invalid_transition`
- [x] Concurrency: two parallel Starts competing for the last Capacity slot give exactly one success and one `409` (row locking in one transaction)
- [x] Board UI: columns in Route order, Capacity bar, cards with code, Product, quantity, Due Date and elapsed time; Start disabled with the reason when blocked; empty states
