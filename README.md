# Manufacturing Tracking

## Overview

A prototype that tracks manufacturing **Orders** through a defined sequence of **Steps** and monitors the **Resources** each Step consumes.

Each **Product** follows a **Route**: a fixed sequence of Steps, for example Design Review → 3D Printing → Heat Treatment → CNC Finishing → Cleaning & Sterilization → Quality Inspection. Each Step:

- can work on several Orders at once, up to its **Capacity**;
- consumes **Material** (stock), **Machine** hours and **Labour** hours.

The app shows where every Order is, which Step is the bottleneck, whether there is enough Material to start the next job, and how much was actually used compared with the standard.

The terms in **bold** are defined in [GLOSSARY.md](GLOSSARY.md). The one-page assignment summary is in [docs/SUMMARY.md](docs/SUMMARY.md).

## Key Features

- **Order lifecycle:** create an Order, Release it onto the line, then Start → Complete it Step by Step until it is Completed. Hold, Resume and Cancel (with a reason) are also available.
- **Production Board:** one column per Step, showing Capacity in use, In Progress and Queued Orders, elapsed time, and Overdue and On Hold badges. Summary tiles sit on top, and the board refreshes every 5 seconds.
- **Rules enforced on the server:**
  - Start is refused when the Step is at Capacity, or when **Available** Material is below standard × quantity.
  - A blocked card shows the reason before anyone clicks.
- **Material Reservation:** Start reserves the Material it needs, so two Orders can never count on the same stock. Two simultaneous Starts on the last slot or the last stock give exactly one success.
- **Actual Consumption:** the Complete dialog is prefilled with **Standard Consumption** × quantity. Edit it and the **Variance** updates as you type. Material is deducted from On Hand when the Step is completed.
- **Traceability:** every action is recorded as an **Order Event**. The Order detail page shows Route progress, standard against actual consumption per Step, and the full timeline.
- **Resources page:**
  - On Hand, Reserved and Available for each Material, with Low warnings naming the Orders that are blocked.
  - Consumption against standard by Resource type over 7, 30 or 90 days.
- **Master data in Django Admin:** Products, Routes, Steps, Capacity, Resources, stock and Standard Consumption.
- **Demo data:** 10 Orders covering every state, with a week of consistent history, loaded on first start.

## Screenshots

**Production Board**: CNC Finishing is at Capacity, so ORD-0004 waits. ORD-0007 is blocked by low Titanium Powder.

![Production Board](docs/screenshots/board.png)

**Orders**: create and release Orders, filter them by status, and see overdue due dates.

![Orders](docs/screenshots/orders.png)

**Order detail**: Route progress, standard against actual consumption, and the Order Event timeline.

![Order detail](docs/screenshots/order-detail.png)

**Resources**: Material stock with a Low warning, and consumption against standard.

![Resources](docs/screenshots/resources.png)

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5.1, Django REST Framework 3.15 |
| Database | PostgreSQL 16 |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, TanStack Query, Tailwind CSS |
| Testing | pytest, pytest-django (API tests against real PostgreSQL) |
| Runtime | Docker Compose |

## Architecture

```mermaid
flowchart LR
    U[Browser] --> F["Next.js frontend<br/>:3000"]
    F -- "/api/* (proxied)" --> B["Django REST API<br/>:8000"]
    A[Django Admin<br/>:8000/admin] --> B
    B --> D[(PostgreSQL)]
```

- **All business rules live in the backend:** `backend/manufacturing/orders.py`. The frontend only renders server state and sends commands; it never computes a status.
- **Errors:**
  - A broken rule returns `409 Conflict` with a machine-readable `code` (`capacity_full`, `insufficient_material`, `invalid_transition`, …) and details. The UI shows it where the action happened.
  - Invalid input returns `400`.
- **Concurrency:** Start, Complete and Cancel each run in one transaction that locks the Order, then the Step, then the Material rows in id order (`select_for_update`). Capacity and stock checks therefore cannot race.
- **Why this split:** [docs/adr/0001-django-rest-and-nextjs.md](docs/adr/0001-django-rest-and-nextjs.md).

## Quick Start

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with the Compose plugin), running
- Git
- Ports **3000** and **8000** free

Nothing else (Python, Node, PostgreSQL) needs to be installed.

### Clone Repository

```sh
git clone https://github.com/ZegamezTnk/manufacturing-tracking.git
cd manufacturing-tracking
```

### Start Application

```sh
docker compose up --build
```

The first start takes a few minutes while the images build. The backend then runs its migrations, seeds master data and the demo Orders, and creates the admin user. It is ready when the log shows `Starting development server at http://0.0.0.0:8000/`.

To run it in the background, add `-d`.

### Access URLs

| What | URL |
|---|---|
| App (Production Board) | http://localhost:3000 |
| Django Admin | http://localhost:8000/admin/ |
| REST API (browsable) | http://localhost:8000/api/orders/, `/api/board/?product=1`, `/api/resources/`, `/api/summary/`, `/api/products/` |

### Demo Credentials

| Where | Username | Password |
|---|---|---|
| Django Admin | `admin` | `admin` |

The web app itself has no login. These are local prototype credentials, set in `docker-compose.yml` (`ADMIN_USERNAME`, `ADMIN_PASSWORD`).

### Stop / Reset

Stop the app (data is kept):

```sh
docker compose down
```

Reset to the original demo data (this deletes all data):

```sh
docker compose down -v
docker compose up -d
```

The demo Orders are created only when the database has no Orders, so a normal restart keeps your changes.

## Demo Walkthrough

These steps follow the demo data. Open http://localhost:3000.

1. **Overview:** the tiles show Pending 1, In Production 5, On Hold 1, Overdue 2 and Completed 2. On the Patient-Specific Implant board:
   - CNC Finishing is full (1/1);
   - ORD-0004 waits for that slot;
   - ORD-0007 cannot start at 3D Printing because it needs 0.45 kg of Titanium Powder and only 0.13 kg is available.
2. **Free a Capacity slot:** press **Complete step** on ORD-0003 (CNC Finishing) and confirm. The slot is freed, and **Start** on ORD-0004 becomes available.
3. **Fix a Material shortage:**
   - On **Resources**, Titanium Powder is marked **Low** and names ORD-0007.
   - In Django Admin → Resources → Titanium Powder, set **On Hand** to `5` and save.
   - Within 5 seconds ORD-0007 can Start.
4. **Run a new Order end to end:** on **Orders**, create a *Surgical Guide*, quantity 2, and press **Create & release**. On the Surgical Guide board, Start and Complete it at each Step. In the Complete dialog, change an actual amount to see the Variance. After the last Step the Order is **Completed**.
5. **Hold and resume:** ORD-0008 is On Hold. Open its **⋯** menu and choose **Resume**. Hold is disabled for In Progress Orders.
6. **Cancel:** on ORD-0009 (In Progress at Design Review), open **⋯** and choose **Cancel order…**. Pick a reason and enter the hours already used. The Order is Cancelled and its Capacity slot is freed.
7. **Release a Pending Order:** on **Orders**, filter by *Pending* and press **Release** on ORD-0010.
8. **Trace history:** open **ORD-0001** (all 6 Steps, consumption against standard, full timeline) and **ORD-0005** (cancelled during Heat Treatment for a quality issue, with partial consumption).
9. **Consumption against plan:** on **Resources**, switch between Material, Machine and Labour, and between 7, 30 and 90 days.

## Testing

Backend: **136 API tests** against a real PostgreSQL test database. They cover:

- every allowed and refused transition;
- the Capacity and stock rules;
- Variance and consumption totals;
- Order Events;
- the demo data;
- the concurrency cases (two parallel Starts on the last slot or the last stock).

```sh
docker compose run --rm backend pytest
```

Frontend type check and lint:

```sh
docker compose run --rm frontend npx tsc --noEmit
docker compose run --rm frontend npm run lint
```

The REST API is the single test seam. Tests drive HTTP endpoints and assert on responses, never on internals, and they were written test-first.

## Project Structure

```
.
├── backend/
│   ├── config/                    Django settings and root URLs
│   ├── manufacturing/
│   │   ├── models.py              Product, Route, Step, Resource, Order, Reservation, ...
│   │   ├── orders.py              Order commands and their rules (Release, Start, Complete, Hold, Resume, Cancel)
│   │   ├── stock.py               Reservations, Available, shortages, consumption totals
│   │   ├── board.py               Production Board payload
│   │   ├── serializers.py, views.py, urls.py   thin HTTP layer
│   │   └── management/commands/   seed_master_data, seed_demo_orders, ensure_admin
│   ├── tests/                     API tests
│   └── entrypoint.sh              migrate + seed on start
├── frontend/src/
│   ├── app/                       pages: / (board), /orders, /orders/[id], /resources
│   ├── components/                Complete Step and Cancel Order dialogs, card menu, sidebar, badges
│   └── lib/                       typed API client, formatting
├── docs/
│   ├── SUMMARY.md                 one-page assignment summary
│   ├── SPEC.md                    functional spec
│   ├── adr/                       architecture decisions
│   └── screenshots/
├── GLOSSARY.md                    domain vocabulary
└── docker-compose.yml
```

## Documentation

| Document | Content |
|---|---|
| [docs/SUMMARY.md](docs/SUMMARY.md) | One-page summary: requirements, functional spec, design, user manual, software summary, how AI tools were used |
| [docs/SPEC.md](docs/SPEC.md) | Functional spec: 61 user stories, state rules, API contract, testing decisions |
| [GLOSSARY.md](GLOSSARY.md) | Domain vocabulary used in code, UI and docs |
| [docs/adr/0001-django-rest-and-nextjs.md](docs/adr/0001-django-rest-and-nextjs.md) | Why a Django REST backend with a separate Next.js frontend |

## Known Limitations

- **No authentication or roles:** there is a single anonymous user. Only Django Admin has a login.
- **Not production-ready:**
  - It runs Django's development server with `DEBUG` on, a placeholder secret key and demo credentials.
  - It is meant for local use only, and there is no hosted deployment.
- **Polling, not push:** screens refresh every 5 seconds; there are no WebSockets.
- **Restocking and master data only in Django Admin:** there is no purchasing flow and no custom UI for them.
- **Simplified process model:** no splitting an Order into lots, no rework or moving back a Step, no scheduling or shift calendars, and no cost calculations.
- **Hold only applies to Queued Orders:** an In Progress Order can only be completed or cancelled.
- **No browser end-to-end tests:** UI behaviour was checked by hand. The automated tests cover the API.
