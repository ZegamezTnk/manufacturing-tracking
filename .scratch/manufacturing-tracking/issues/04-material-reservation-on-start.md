# 04: Material Reservation on Start

**What to build:** Starting an Order checks that every Material the Step needs has enough Available stock (Standard Consumption x quantity) and creates a Reservation for it. If stock is short, Start is refused and the card shows exactly what is missing (needed vs available) before the operator clicks.

**Blocked by:** 03 (Production Board and Start within Capacity)

**Status:** ready-for-agent

- [x] Start creates active Reservations for each Material of the Step; Available = On Hand minus active Reservations
- [x] Insufficient stock returns `409 insufficient_material` with a list of {resource, needed, available}
- [x] Board `blocked_reason` includes the shortage for Queued Orders that cannot start
- [x] Concurrency: two parallel Starts that together exceed Available stock give exactly one success
- [x] The Capacity check and the stock check run in the same transaction
