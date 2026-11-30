# 06: Hold and Resume from the card menu

**What to build:** Each Order card on the board has a "more actions" menu. A supervisor can put a Queued Order On Hold and Resume it later; it returns to Queued at the same Step. For an In Progress Order, Hold is shown disabled with the explanation that only Queued Orders can be held. Held Orders stay in their Step's column with an On Hold marker.

**Blocked by:** 03 (Production Board and Start within Capacity)

**Status:** ready-for-agent

- [x] `POST /api/orders/{id}/hold` works only for In Production + Queued; it sets On Hold and keeps the current Step
- [x] `POST /api/orders/{id}/resume` works only for On Hold; it returns to In Production + Queued at the same Step
- [x] Any other case returns `409 invalid_transition`; Held and Resumed Order Events are written
- [x] An On Hold Order cannot be started
- [x] Board: card menu (Hold or Resume; Hold disabled with the reason when In Progress), On Hold badge, Resume button on held cards
