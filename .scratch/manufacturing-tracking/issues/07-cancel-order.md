# 07: Cancel Order

**What to build:** A supervisor cancels an Order from the card menu or the Order detail page through the Cancel Order dialog. A reason is required (Customer request, Design change, Quality issue, Other), with an optional note. If the Order is In Progress, the dialog asks how much of each Resource was used so far; cancelling records that, deducts the used Material, releases the rest of the Reservation and frees the Capacity slot. The dialog states these effects and that the action cannot be undone.

**Blocked by:** 05 (Complete Step with Actual Consumption), 06 (Hold and Resume)

**Status:** ready-for-agent

- [x] `POST /api/orders/{id}/cancel` with `{reason, note?, actuals?}` works for Pending, In Production (Queued or In Progress) and On Hold
- [x] A reason is required; actuals are required when the Order is In Progress (`400` otherwise)
- [x] Cancelling an In Progress Order records Actual Consumption, deducts the used Material, releases the remaining Reservation and frees Capacity
- [x] Completed or Cancelled Orders reject every action with `409 invalid_transition`
- [x] A Cancelled Order Event is written with the reason and note
- [x] Dialog: reason select, consumption inputs only when In Progress, a "What happens" summary, confirm disabled until a reason is chosen; reachable from the card menu
- [x] Reachable from the Order detail page (done with ticket 08)
