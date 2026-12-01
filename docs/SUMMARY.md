# Manufacturing Tracking: summary

## 1. Requirements

Orders run through a defined sequence of working steps. Each step handles several orders at once and consumes materials, machine time and labour. Users must be able to create orders and advance them through the steps, see what is in progress at each step, observe resource consumption as work progresses, and get an overview of all orders, with progress traceable afterwards.

## 2. From requirements to functional spec

I first fixed the vocabulary ([GLOSSARY](../GLOSSARY.md)). An **Order** follows its **Product**'s **Route** of **Steps**. Each Step has a **Capacity** and a **Standard Consumption** of **Resources**: **Material** held as stock, plus **Machine** and **Labour** hours. I then answered 25 design questions to turn the open parts of the brief into rules:

- **Release** queues a Pending Order at the first Step.
- **Start** is refused when the Step is at Capacity, or when **Available** Material (On Hand minus active **Reservations**) is below standard × quantity. When Start succeeds, it reserves that Material.
- **Complete** records **Actual Consumption** and its **Variance**, deducts Material from stock, and queues the Order at the next Step. After the last Step the Order is Completed.
- **Hold** applies only to a Queued Order. **Cancel** needs a reason and records any partial consumption.
- Every action writes an **Order Event**, so an Order's history can always be rebuilt.

The result is the [functional spec](SPEC.md): 61 user stories, a state table and the REST contract. It was delivered as 13 end-to-end slices.

## 3. Software design

- **Architecture:** a Django REST Framework API on PostgreSQL and a separate Next.js + TypeScript UI, started with one `docker compose up` ([ADR 0001](adr/0001-django-rest-and-nextjs.md)).
- **Rules on the server:** every rule lives in one backend module. A broken rule returns `409` with a code (`capacity_full`, or `insufficient_material` with the shortages), and the UI shows that reason where the action happened.
- **Concurrency:** Start, Complete and Cancel lock the Order, the Step and the Material rows in one transaction. Two simultaneous Starts on the last slot or the last stock therefore produce exactly one success.
- **Tests:** 136 API tests against real PostgreSQL, written test-first. They cover every transition, Capacity, stock, Variance, Order Events and concurrency.
- **Master data:** Products, Routes, Steps, Resources and Standard Consumption are edited in Django Admin.

## 4. User manual

Run `docker compose up --build` and open http://localhost:3000. Demo Orders are already loaded in every state.

1. **Production Board:** each Step shows its Capacity in use, with In Progress and Queued Orders. The tiles count Pending, In Production, On Hold, Overdue and Completed. A blocked card says why: ORD-0004 waits for a CNC slot, and ORD-0007 lacks Titanium Powder.
2. **Start** a Queued Order. **Complete step** opens a dialog with the standard amounts prefilled; edit them and the Variance updates. Completing ORD-0003 frees CNC for ORD-0004.
3. **⋯ menu:** Hold, Resume or Cancel (with a reason).
4. **Orders:** create an Order, and release it at once or later. Filter the list by status.
5. **Order detail** (click a code): Route progress, standard against actual consumption, and the event timeline.
6. **Resources:** stock On Hand, Reserved and Available, Low warnings with the Orders they block, and consumption against standard over 7, 30 or 90 days.
7. **Django Admin** (http://localhost:8000/admin/, `admin`/`admin`): restock Titanium Powder and ORD-0007 can start.

## 5. Software summary

Python 3.12, Django 5.1, DRF and PostgreSQL 16 on the backend. Next.js 16, React 19, TypeScript, TanStack Query (polling every 5 s) and Tailwind on the frontend. pytest for tests. Docker Compose runs it. Out of scope: authentication, splitting Orders into lots, rework, scheduling, and purchasing through the UI.

## 6. How AI tools were used

I built this with Claude Code, following a structured process:

1. The AI questioned the brief one decision at a time, and I made each decision.
2. It drew a design of every screen, which I adjusted.
3. It wrote the spec and the tickets, which I approved.
4. It implemented each ticket test-first, and I reviewed each one before the next.

I checked the output rather than trusting it. For example, a concurrency test passed even with its lock removed, so it was rewritten until it failed without the lock. A seed that overwrote Admin edits was fixed. A Next.js version with known vulnerabilities was upgraded. The domain decisions, the scope and the final review are mine; the AI drafted the code, the tests and the documents.
