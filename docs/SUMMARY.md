# Manufacturing Tracking: one-page summary

## 1. Requirement summary

A manufacturer moves each **Order** through a fixed sequence of **Steps** (its **Product**'s **Route**). Each Step can work on several Orders at once, up to its **Capacity**, and consumes **Resources**: **Material** (stock), **Machine** hours and **Labour** hours. The system must show where every Order is, stop work that the line cannot take, and record how much of each Resource was actually used, so that progress can be traced afterwards.

## 2. From requirements to functional spec

The brief was turned into a spec through 25 recorded design questions, each answered by me. The answers became a shared vocabulary ([GLOSSARY.md](../GLOSSARY.md)) and an explicit set of rules:

- **Order Status:** Pending → In Production → Completed, plus On Hold and Cancelled. **Step Status:** Queued → In Progress → Done.
- **Release** puts a Pending Order Queued at the first Step.
- **Start** is refused when the Step is at Capacity, or when **Available** Material (On Hand minus active **Reservations**) is less than **Standard Consumption** × quantity. A successful Start reserves that Material.
- **Complete** records **Actual Consumption** (prefilled from the standard, editable) and its **Variance**. It deducts the Material from **On Hand**, releases the Reservation, and Queues the Order at the next Step, or marks it Completed after the last Step.
- **Hold** applies only to a Queued Order. **Cancel** needs a reason, and for an In Progress Order it also records what was already used.
- Every action writes one **Order Event**, so an Order's history can always be rebuilt.

The spec lists 61 user stories, a state table and the REST contract. It was then cut into 13 vertical tickets, each one end-to-end from the database to the UI ([.scratch/manufacturing-tracking/](../.scratch/manufacturing-tracking/spec.md)).

## 3. Software design

- **Architecture:** a Django REST Framework API on PostgreSQL, and a separate Next.js + TypeScript frontend, all started with `docker compose`. The reasons are in [ADR 0001](adr/0001-django-rest-and-nextjs.md).
- **Business rules:** all of them live in one backend module, `orders.py`, with helpers in `stock.py` and `board.py`. Views only translate HTTP. A broken rule returns `409 {code, detail}`, for example `capacity_full` or `insufficient_material` with the shortages listed, and the UI shows that message where it happened. The frontend never computes a status.
- **Concurrency:** Start, Complete and Cancel each run in one transaction that locks the Order, then the Step, then the Material rows in id order (`select_for_update`). Two simultaneous Starts on the last slot or the last stock give exactly one success. Tests prove this, and they were checked to fail when either lock is removed.
- **Testing:** the REST API is the only test seam. There are 136 pytest tests against real PostgreSQL, written test-first. They cover every transition allowed and refused, Capacity, stock, Variance, the Order Events and the concurrency rules.
- **Master data:** Products, Routes, Steps, Resources and Standard Consumption are seeded and edited in Django Admin.

## 4. User manual

Start the system with `docker compose up --build`, then open http://localhost:3000. The demo data already contains Orders in every state.

1. **Production Board** (home): there is one column per Step, with Capacity in use and the Queued and In Progress Orders. The tiles at the top count Pending, In Production, On Hold, Overdue and Completed in the last 7 days. A blocked card says why it is blocked: ORD-0004 waits because CNC Finishing is full, and ORD-0007 waits because there is not enough Titanium Powder.
2. **Start / Complete:** press Start on a Queued card. Complete step opens a dialog with the standard amounts already filled in. Correct any amount and the Variance updates as you type. Try it on ORD-0003, which frees CNC Finishing for ORD-0004.
3. **⋯ menu:** Put on hold and Resume (try ORD-0008). Cancel order asks for a reason, and asks for the amounts used if the Order is In Progress.
4. **Orders:** create an Order (Product, quantity, Due Date). Use Create to leave it Pending, or Create & release to queue it at once. You can filter the list by status, and overdue Orders are flagged.
5. **Order detail** (click any Order code): shows the Route progress, the standard and actual consumption per Step, active Reservations and the Order Event timeline. ORD-0001 and ORD-0005 are good examples.
6. **Resources:** shows On Hand, Reserved and Available for each Material, with a Low badge and the Orders a shortage is blocking. Below that is the consumption against standard per Resource for 7, 30 or 90 days.
7. **Django Admin** (http://localhost:8000/admin/, `admin`/`admin`): change master data or restock Material. Raising Titanium Powder unblocks ORD-0007.

## 5. Software summary

| | |
|---|---|
| Backend | Python 3.12, Django 5.1, DRF 3.15, PostgreSQL 16 |
| Frontend | Next.js 16, React 19, TypeScript, TanStack Query (the board polls every 5 s), Tailwind CSS |
| Tests | pytest + pytest-django: 136 API tests, including concurrency |
| Run | Docker Compose: `db`, `backend` (migrates and seeds on start), `frontend` |
| Out of scope | Authentication and roles, lots, rework, scheduling, purchasing through the UI, WebSockets, hosted deployment |

## 6. How AI tools were used

I built this with **Claude Code**, using Matt Pocock's engineering skills to keep the AI on a defined process rather than free-form generation:

1. **Grilling:** the AI questioned the brief one decision at a time (25 questions, such as "can an Order be split into lots?" and "is Hold allowed while In Progress?"). I made each decision. The answers became the GLOSSARY and ADR 0001.
2. **Design first:** the AI drew a clickable design canvas of every screen, and I adjusted it before any code was written.
3. **Spec and tickets:** the AI turned the decisions into the spec and 13 tickets, which I reviewed and approved.
4. **TDD per ticket:** for each ticket the AI wrote a failing API test, then the code, then checked the UI in a browser. I reviewed every ticket before starting the next.

AI output was checked rather than trusted. Some examples:

- A concurrency test passed even with its lock removed. It was rewritten until it failed without the lock.
- The seed was overwriting Admin edits on every restart. It was fixed, and a regression test was added.
- The Next.js version first chosen had critical CVEs, so it was upgraded.

The domain decisions, the scope cuts and the final review are mine. The AI drafted the code, the tests and these documents.
