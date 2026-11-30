# 11: Demo seed data in every state

**What to build:** On first start, the database holds 8-10 demo Orders spread over every Order Status and Step Status, built by running the real commands (create, release, start, complete, hold, cancel) so Order Events, Reservations and consumption are consistent. The data shows at least two overdue Orders, one Step at full Capacity with an Order waiting, and Titanium Powder low enough that one Queued Order is blocked at 3D Printing.

**Blocked by:** 05 (Complete Step with Actual Consumption), 06 (Hold and Resume), 07 (Cancel Order)

**Status:** ready-for-agent

- [x] The seed runs automatically on an empty database and is safe to run twice (no duplicates)
- [x] Every Order Status and Step Status appears at least once
- [x] At least two overdue Orders; one full Step with a waiting Order; one Order blocked by Titanium Powder
- [x] An API test asserts the seeded state (counts, blocked reason, overdue flags)
