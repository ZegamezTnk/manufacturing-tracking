# 02: Create and release Orders, Orders page

**What to build:** A planner creates an Order (Product, quantity, optional Due Date) on the Orders page, either as Pending ("Create") or straight into the line ("Create & release"). A Pending Order can be Released, becoming Queued at the first Step of its Route. The Orders page lists every Order with Product, quantity, current Step, Step Status, Order Status, Due Date and last Order Event, filterable by Order Status with counts. Order Events start being recorded here.

**Blocked by:** 01 (Walking skeleton and master data)

**Status:** ready-for-agent

- [x] `POST /api/orders/` creates an Order with a sequential code (ORD-0001, ORD-0002, ...); `release: true` also releases it
- [x] Quantity must be a whole number of at least 1 and Product is required (`400` otherwise)
- [x] `POST /api/orders/{id}/release` moves a Pending Order to In Production + Queued at Step 1; any other status returns `409 invalid_transition`
- [x] `GET /api/orders/?status=` lists and filters Orders; the response includes counts per status
- [x] Created and Released Order Events are written, one per successful action
- [x] Orders page: create form (shows the Product's Route), status filter chips with counts, table of Orders with a Release action for Pending ones
- [x] Order codes in the table link to the Order detail page (done with ticket 08)
