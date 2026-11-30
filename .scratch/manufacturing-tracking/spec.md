# Spec: Manufacturing Tracking prototype

Status: ready-for-agent

Design canvas: https://claude.ai/artifact/A4LAmgtr624yzVicR6J6V1 (Production Board, Complete Step dialog, Cancel Order dialog, Orders, Order detail, Resources)
Vocabulary: `GLOSSARY.md`. Architecture: `docs/adr/0001-django-rest-and-nextjs.md`.

## Problem Statement

A manufacturer runs each **Order** through a defined sequence of **Steps** (for example Design Review → 3D Printing → … → Quality Inspection). Each **Step** can work on several **Orders** at once and consumes **Resources**: **Material**, **Machine** time and **Labour**. Today there is no single place to see where every **Order** is, which **Step** is backed up, whether there is enough **Material** to start the next job, or how much of each **Resource** was actually used against what was planned. Progress is not traceable after the fact.

This prototype is also the deliverable for a software-engineer assessment, which is judged mainly on the reasoning about the process as a whole, the code quality and the user journey.

## Solution

A web application where a user can:

- create **Orders** for a **Product**, **Release** them into the line, and move them through the **Product**'s **Route** one **Step** at a time (Start → Complete);
- see, on a **Production Board**, what is **Queued** and **In Progress** at every **Step**, how much **Capacity** is in use, and why a **Queued** **Order** cannot start;
- record **Actual Consumption** when a **Step** is completed (prefilled from **Standard Consumption** × quantity) and see the **Variance**;
- see **Material** stock as **On Hand**, **Reservation** and **Available**, and consumption per **Resource** against standard;
- put **Queued** **Orders** **On Hold**, resume them, and cancel **Orders** with a reason, recording what was already consumed;
- open any **Order** and read its full history of **Order Events**.

Every rule is enforced on the server. Master data (**Products**, **Routes**, **Steps**, **Resources**, **Standard Consumption**) is seeded and edited in Django Admin. The whole stack starts with one `docker compose up`.

## User Stories

### Orders

1. As a planner, I want to create an **Order** by choosing a **Product**, a quantity and an optional **Due Date**, so that work for it can be tracked.
2. As a planner, I want each new **Order** to get a readable sequential code (ORD-0001, ORD-0002, …), so that people can refer to it unambiguously.
3. As a planner, I want a new **Order** to start as Pending, so that accepting an order and putting it on the line are separate decisions.
4. As a planner, I want to **Release** a Pending **Order**, so that it becomes **Queued** at the first **Step** of its **Route**.
5. As a planner, I want a "Create & release" shortcut, so that I can do both in one action when the line is ready.
6. As a planner, I want quantity to be a positive whole number and the **Product** to be required, so that invalid **Orders** cannot be created.
7. As a planner, I want to see the **Route** of the selected **Product** while creating an **Order**, so that I know which **Steps** it will pass through.
8. As a planner, I want a list of all **Orders** with their **Product**, quantity, current **Step**, **Step Status**, **Order Status**, **Due Date** and last **Order Event**, so that I get an overview of everything in one table.
9. As a planner, I want to filter the **Order** list by **Order Status**, with a count on each filter, so that I can focus on what matters now.
10. As a planner, I want **Orders** past their **Due Date** and not Completed to be marked overdue, so that late work stands out.

### Production Board

11. As a supervisor, I want a board with one column per **Step** of a **Route**, in **Route** order, so that I can see the flow of work.
12. As a supervisor, I want to switch the board between **Products**' **Routes**, so that I can see every line.
13. As a supervisor, I want each column split into **In Progress** and **Queued**, so that I can tell running work from waiting work.
14. As a supervisor, I want each column to show **Capacity** used (e.g. 2 / 3) with a bar that changes colour when full, so that I can spot bottlenecks.
15. As a supervisor, I want each **Order** card to show code, **Product**, quantity, **Due Date**, overdue and **On Hold** markers, so that I can prioritise.
16. As a supervisor, I want **In Progress** cards to show how long they have been running, so that I can spot stuck work.
17. As a supervisor, I want summary counts (Pending, In Production, On Hold, Overdue, Completed in the last 7 days) above the board, so that I see overall status at a glance.
18. As a supervisor, I want the board to refresh automatically every few seconds, so that it stays current while several people work.
19. As an operator, I want an empty-state message in a column with nothing running or queued, so that an empty column is clearly empty and not still loading.

### Starting a Step

20. As an operator, I want to Start a **Queued** **Order**, so that it becomes **In Progress** at that **Step**.
21. As an operator, I want Start to be refused when the **Step** is at **Capacity**, with that reason shown, so that a **Step** never runs more **Orders** than it can handle.
22. As an operator, I want Start to be refused when **Available** **Material** is less than **Standard Consumption** × quantity, with each shortage listed (needed vs available), so that I know exactly what is missing.
23. As an operator, I want the reason a **Queued** **Order** cannot start to be visible on its card before I click, so that I don't have to try it to find out.
24. As a planner, I want Start to create a **Reservation** of the needed **Material**, so that two **Orders** cannot both count on the same stock.
25. As a planner, I want two simultaneous Starts that would together exceed **Capacity** or stock to result in exactly one success, so that the rules hold under concurrency.

### Completing a Step

26. As an operator, I want to Complete an **In Progress** **Order**, so that the **Step** is recorded as **Done**.
27. As an operator, I want the Complete dialog to prefill every **Resource** of the **Step** with **Standard Consumption** × quantity, so that I only change what differs.
28. As an operator, I want to edit the actual quantity of each **Resource** and see the **Variance** (amount and %) update immediately, so that I notice mistakes before confirming.
29. As an operator, I want actual quantities to be zero or more, so that impossible values are rejected.
30. As an operator, I want to see which **Step** the **Order** goes to next, so that I know where it will appear.
31. As a planner, I want Complete to deduct **Actual Consumption** of **Material** from **On Hand** and release the **Reservation**, so that stock reflects what was really used.
32. As a planner, I want Complete to record **Machine** and **Labour** hours as **Actual Consumption**, so that time usage is tracked like **Material**.
33. As an operator, I want a completed **Order** to move automatically to **Queued** at the next **Step**, so that nobody has to move it by hand.
34. As a planner, I want an **Order** that completes the last **Step** to become Completed, so that finished work leaves the board.
35. As a planner, I want Complete to be allowed even if actual **Material** exceeds the **Reservation**, as long as **On Hand** covers it, so that real overuse can be recorded.
36. As an operator, I want Complete refused if actual **Material** would make **On Hand** negative, with the reason shown, so that stock never goes below zero.

### Hold and resume

37. As a supervisor, I want to put a **Queued** **Order** **On Hold** from the card's menu, so that it stops being eligible to start.
38. As a supervisor, I want hold to be unavailable for an **In Progress** **Order**, with an explanation, so that I understand the rule.
39. As a supervisor, I want to resume an **On Hold** **Order**, so that it returns to **Queued** at the same **Step**.
40. As a supervisor, I want **On Hold** **Orders** to stay visible on their **Step**'s column with an **On Hold** marker, so that held work is not forgotten.

### Cancel

41. As a supervisor, I want to cancel an **Order** that is Pending, **Queued**, **On Hold** or **In Progress**, so that work that is no longer needed leaves the line.
42. As a supervisor, I want to give a reason (Customer request, Design change, Quality issue, Other) and an optional note when cancelling, so that the history explains why.
43. As a supervisor, I want the Cancel button disabled until a reason is chosen, so that no cancellation is unexplained.
44. As a supervisor, I want to enter the **Resources** already used when cancelling an **In Progress** **Order**, so that partial consumption is not lost.
45. As a planner, I want cancellation to deduct what was used, release the rest of the **Reservation**, and free the **Capacity** slot, so that stock and **Capacity** stay correct.
46. As a supervisor, I want the Cancel dialog to state these effects before I confirm, and that it cannot be undone, so that I cancel knowingly.
47. As a planner, I want Completed and Cancelled **Orders** to accept no further actions, so that history cannot be changed.

### Traceability

48. As an auditor, I want every change of state (created, released, started, completed, held, resumed, cancelled) recorded as an **Order Event** with a timestamp and **Step**, so that I can reconstruct what happened.
49. As an auditor, I want an **Order** detail page showing **Route** progress (done, current, not reached), so that I see how far it got.
50. As an auditor, I want the **Order** detail page to show **Standard Consumption** vs **Actual Consumption** and **Variance** per **Step** and **Resource**, so that I can see where it used more or less than planned.
51. As an auditor, I want the **Order** detail page to list its **Order Events** newest first, so that I can read its history.
52. As an auditor, I want the detail page to show any active **Reservation**, so that I know what stock this **Order** is holding.
53. As an operator, I want to open an **Order**'s detail page from its card or its row in the list, so that history is one click away.

### Resources

54. As a planner, I want each **Material** shown with **On Hand**, **Reservation** and **Available**, so that I know what I can still start.
55. As a planner, I want a **Material** marked Low when **Available** falls below 30 % of **On Hand**, with any **Order** it is blocking named, so that I can reorder in time.
56. As a planner, I want consumption per **Resource** over the last 7 days, standard vs actual with **Variance**, so that I can see which **Resources** run over plan.
57. As a planner, I want to filter that consumption by **Resource** type (**Material**, **Machine**, **Labour**), so that I can compare like with like.

### Master data and running the prototype

58. As an administrator, I want to manage **Products**, **Routes**, **Steps** (order, **Capacity**), **Resources** (type, unit, **On Hand**) and **Standard Consumption** in Django Admin, so that the process can be changed without code.
59. As an assessor, I want the app seeded with a realistic data set (two **Products**, **Orders** in every state, at least one overdue **Order**, and one low **Material** that blocks a Start), so that every screen and rule can be seen right away.
60. As an assessor, I want to start the whole system with one command and clear README instructions, so that I can run it locally without setup trouble.
61. As an assessor, I want a one-page summary of requirements, functional spec, design, user manual and how AI tools were used, so that I can follow the reasoning.

## Implementation Decisions

### Architecture
- Monorepo with a Django + Django REST Framework backend on PostgreSQL, and a Next.js + TypeScript frontend (App Router, Tailwind CSS, shadcn/ui, TanStack Query). One `docker compose up` starts Postgres, the backend (migrations and seed run on start) and the frontend. See ADR 0001.
- All business rules live in the backend. The frontend only renders server state and sends commands; it never computes a status.
- Code names follow `GLOSSARY.md` exactly (`Reservation`, not `Allocation`; `Step`, not `Stage`).

### Domain model (backend)
- **Route**: name. **Step**: belongs to a Route, `position` (1..n, unique per Route), name, `capacity` (positive int).
- **Product**: name, belongs to one Route.
- **Resource**: name, `type` (Material | Machine | Labour), unit; `on_hand` (decimal) only meaningful for Material.
- **Standard Consumption**: (Step, Resource) → quantity per unit of Product; unique per pair.
- **Order**: sequential code, Product, quantity (≥1), optional due date, `status` (Pending | In Production | On Hold | Completed | Cancelled), `current_step` (null when Pending/Completed/Cancelled), `step_status` (Queued | In Progress | null), timestamps for created and for entering the current step status.
- **Reservation**: Order, Step, Resource (Material), quantity, released timestamp (null while active). Reserved total for a Material = sum of active Reservations. Available = on_hand − reserved.
- **Actual Consumption**: Order, Step, Resource, standard quantity (snapshotted at record time), actual quantity, recorded timestamp. Variance is derived.
- **Order Event**: Order, type (Created | Released | Started | Completed | Held | Resumed | Cancelled), Step (nullable), timestamp, optional reason/note.

### State rules
| Action | Allowed when | Effect |
|---|---|---|
| Release | status Pending | In Production, first Step, Queued |
| Start | In Production + Queued; Step below Capacity; every Material Available ≥ standard × qty | In Progress; active Reservations created |
| Complete | In Production + In Progress; actuals given for the Step's Resources, each ≥ 0; Material actual ≤ on_hand | Actual Consumption recorded; Material on_hand reduced by actual; Reservations released; next Step Queued, or Completed if last |
| Hold | In Production + Queued | On Hold (keeps current Step) |
| Resume | On Hold | In Production + Queued at the same Step |
| Cancel | Pending, In Production (Queued or In Progress), On Hold; reason required | Cancelled; if In Progress, actuals recorded like Complete (may be partial) and Reservations released |

- Every successful action writes exactly one Order Event.
- Start, Complete and Cancel run in one database transaction that locks the Step's in-progress Orders and the affected Resource rows (`select_for_update`), so Capacity and stock checks cannot race.

### API contract (REST, JSON)
- `GET /api/products/` — Products with their Route's Steps in order.
- `GET /api/board/?product=<id>` — for each Step: capacity, in-use count, In Progress Orders (with started-at) and Queued/On Hold Orders, each Queued Order with `can_start` and a `blocked_reason` (capacity, or a shortage list of Material, needed, available).
- `GET /api/summary/` — counts by Order Status, overdue count, completed in the last 7 days.
- `GET /api/orders/?status=<status>` — list; `POST /api/orders/` — `{product, quantity, due_date?, release?}`.
- `GET /api/orders/{id}/` — detail: Route progress per Step, Standard vs Actual Consumption per Step, active Reservations, Order Events newest first.
- `POST /api/orders/{id}/release|start|hold|resume` — no body.
- `POST /api/orders/{id}/complete` — `{actuals: [{resource, quantity}]}`; the response includes the Order's new state.
- `POST /api/orders/{id}/cancel` — `{reason, note?, actuals?}` (actuals required when In Progress).
- `GET /api/resources/?days=7` — Materials with on_hand, reserved, available, low flag and blocked Orders; consumption per Resource (standard total, actual total, variance) over the period, filterable by `type`.
- A rule violation returns `409 Conflict` with a machine-readable `code` (`invalid_transition`, `capacity_full`, `insufficient_material`, `insufficient_stock`) and details; invalid input returns `400`.

### Frontend
- Screens follow the design canvas: Production Board (home), Orders (list plus create form), Order detail, Resources, Complete Step dialog, Cancel Order dialog, and a ⋯ card menu (Hold/Resume, Cancel).
- Data via TanStack Query: refetch after every command, and poll the board every 5 seconds.
- Server `409` details are shown inline (on the card or in the dialog), not as generic errors.
- UI copy in English.

### Seed data
- Products: Patient-Specific Implant (Design Review → 3D Printing → Heat Treatment → CNC Finishing → Cleaning & Sterilization → Quality Inspection) and Surgical Guide (Design Review → 3D Printing → Post-processing → Quality Inspection).
- Resources: Titanium Powder (kg), Resin (L), Argon Gas (m³), Cutting Fluid (L); 3D Printer, Furnace, CNC Machine (h); Engineer, Technician (h).
- 8–10 Orders (the counts on the design canvas are illustrative) covering every status and step status; at least two overdue; Titanium Powder low enough that one Queued Order is blocked at 3D Printing; at least one Step at full Capacity with a waiting Order; history consistent with Order Events and consumption.

## Testing Decisions

- One test seam: the REST API. Every test drives the backend over HTTP with pytest + DRF's API client against a real PostgreSQL test database, and asserts only on responses and on follow-up GETs. No tests call models or internal functions directly, so internals can be refactored freely.
- Written test-first (red → green → refactor).
- Coverage targets, each as behaviour seen through the API:
  - every allowed transition in the state table, and every disallowed one returning `409 invalid_transition`;
  - Capacity: Start refused at Capacity; freed by Complete and by Cancel;
  - stock: Start refused with a correct shortage list; Reservation reflected in `/resources`; Complete deducts actual and releases the reservation; overuse within on_hand allowed; on_hand never negative;
  - Cancel of an In Progress Order records partial consumption and releases the rest; reason required;
  - Variance and 7-day consumption totals;
  - board payload: grouping, `can_start` and `blocked_reason`;
  - Order Events: exactly one per successful action, with correct type and Step;
  - concurrency: two parallel Starts on the last Capacity slot (or the last stock) produce one success and one `409`.
- If time allows: one Playwright end-to-end test of the happy path (create & release → Start → Complete each Step → Completed) through the real UI.
- No prior art: the repository is empty, so these tests set the pattern.

## Out of Scope

- Authentication, users and roles (single anonymous user).
- Splitting an Order into lots; rework or moving an Order back to an earlier Step.
- Scheduling, machine-level allocation, shift calendars.
- Purchasing or restocking Material through the UI (done via Django Admin).
- Real-time push (WebSockets); polling is used instead.
- Custom UI for master data (Django Admin is used).
- Hosted deployment (local Docker only unless time remains).
- Cost and money calculations.

## Further Notes

- Deliverables also include `README.md` (setup and run) and `docs/SUMMARY.md` (about one page, in English: requirement summary, how requirements became the functional spec, software design, short user manual, software summary, and how AI tools were used).
- The seed's domain (titanium implants and surgical guides) is assumed to match the hiring company's business; if that is wrong, only the seed changes.
- Timestamps between Start and Complete are shown as elapsed time only; Machine and Labour consumption always comes from the user-confirmed actuals.
