# 05: Complete Step with Actual Consumption

**What to build:** An operator completes an In Progress Order in the Complete Step dialog. Each Resource of the Step is prefilled with Standard Consumption x quantity; the operator edits actual values and sees the Variance update live, plus where the Order goes next. Confirming records Actual Consumption, deducts Material from On Hand, releases the Reservation, and moves the Order to Queued at the next Step, or to Completed after the last Step.

**Blocked by:** 04 (Material Reservation on Start)

**Status:** ready-for-agent

- [x] `POST /api/orders/{id}/complete` with `{actuals: [{resource, quantity}]}` requires a value of at least 0 for every Resource of the Step (`400` otherwise)
- [x] Actual Consumption stores a snapshot of the standard quantity and the actual quantity
- [x] Material On Hand is reduced by the actual; the Order's Reservations for that Step are released
- [x] An actual above the Reservation is accepted when On Hand covers it; an actual that would make On Hand negative returns `409 insufficient_stock`
- [x] The Order moves to Queued at the next Step, or to Completed (no current Step) after the last; a Completed Order Event is written
- [x] Complete on an Order that is not In Progress returns `409 invalid_transition`
- [x] Dialog: prefilled inputs, live Variance (amount and %), next Step shown, server errors inline
