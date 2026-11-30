# 08: Order detail page

**What to build:** Opening an Order (from a board card or the Orders table) shows its Route progress (done, current, not reached, with times), Standard vs Actual Consumption and Variance per Step and Resource, any active Reservation, and its Order Events newest first. The page offers the actions that are valid for the Order's current state.

**Blocked by:** 05 (Complete Step with Actual Consumption)

**Status:** ready-for-agent

- [x] `GET /api/orders/{id}/` returns Route progress per Step, consumption rows (standard, actual, variance), active Reservations and Order Events newest first
- [x] Overdue Orders are marked with how many days late they are
- [x] The page shows Complete for In Progress Orders, Hold only when Queued, and Cancel (linking to the Cancel dialog once ticket 07 is done)
- [x] Order codes on the board and in the Orders table link here
