# Manufacturing Tracking

A prototype that tracks each **Order** through its **Product**'s **Route** of **Steps** and monitors how much of each **Resource** (**Material**, **Machine** time, **Labour**) every Step consumes. It shows where every Order is, which Step is at **Capacity**, whether there is enough Material to start the next job, and how actual use compares with the standard.

- One-page summary (requirements, spec, design, user manual, how AI was used): [docs/SUMMARY.md](docs/SUMMARY.md)
- Vocabulary: [GLOSSARY.md](GLOSSARY.md) · Architecture decision: [docs/adr/0001-django-rest-and-nextjs.md](docs/adr/0001-django-rest-and-nextjs.md)
- Full spec and tickets: [.scratch/manufacturing-tracking/](.scratch/manufacturing-tracking/spec.md)
- Built with Claude Code and the [mattpocock/skills](https://github.com/mattpocock/skills) engineering skills (installed locally, not committed). `CLAUDE.md` and `docs/agents/` are the project's instructions for those agents.

## Stack

Django 5.1 + Django REST Framework on PostgreSQL 16 · Next.js 16 (React 19, TypeScript, TanStack Query, Tailwind CSS) · pytest · Docker Compose.

## Run it

**Prerequisites:** Docker Desktop (or Docker Engine with the Compose plugin) running, and ports 3000 and 8000 free. Nothing else needs to be installed.

```sh
docker compose up --build
```

The first start takes a few minutes while the images build. The backend then runs its migrations, seeds master data and 10 demo Orders, and creates the admin user. It is ready when the log shows `Starting development server at http://0.0.0.0:8000/`.

| What | URL |
|---|---|
| App (Production Board) | http://localhost:3000 |
| REST API | http://localhost:8000/api/orders/, `/api/board/?product=1`, `/api/resources/`, `/api/summary/`, `/api/products/` (browsable in a browser) |
| Django Admin (master data, restocking) | http://localhost:8000/admin/ with user `admin`, password `admin` |

The admin login is a local prototype credential, set in `docker-compose.yml` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`).

The demo data is created only when the database has no Orders, so restarting keeps your changes. To start over from the demo data:

```sh
docker compose down -v
docker compose up
```

## Run the tests

Backend: 136 API tests against a real PostgreSQL test database, including the concurrency tests for Capacity and stock.

```sh
docker compose run --rm backend pytest
```

Frontend type check and lint:

```sh
docker compose run --rm frontend npx tsc --noEmit
docker compose run --rm frontend npm run lint
```

## Try it

On the demo data, open the board and:

1. Complete **ORD-0003** at CNC Finishing. That frees the Step's only slot, and **ORD-0004** can Start.
2. Look at **ORD-0007** at 3D Printing. It is blocked because there is not enough Titanium Powder. In Django Admin, raise the **On Hand** of Titanium Powder, and ORD-0007 can Start.
3. Resume **ORD-0008** from its ⋯ menu, then Release **ORD-0010** on the Orders page.
4. Open **ORD-0001** (Completed) and **ORD-0005** (Cancelled) for their full history.

The full walkthrough is in [docs/SUMMARY.md](docs/SUMMARY.md#4-user-manual).

## Layout

```
backend/
  manufacturing/
    orders.py        every Order command and its rules (Release, Start, Complete, Hold, Resume, Cancel)
    stock.py         Reservations, Available, shortages, consumption totals
    board.py         the Production Board payload
    views.py         thin HTTP layer: rule violation -> 409 {code, detail}, bad input -> 400
    management/commands/   seed_master_data, seed_demo_orders, ensure_admin
  tests/             API tests (the single test seam)
frontend/src/
  app/               pages: board (/), orders, orders/[id], resources
  components/        Complete Step and Cancel Order dialogs, card menu, badges
  lib/api.ts         typed API client
```

## Out of scope

Authentication and roles, splitting Orders into lots, rework, scheduling, purchasing through the UI (restock in Django Admin), real-time push (the board polls every 5 seconds), and hosted deployment.
