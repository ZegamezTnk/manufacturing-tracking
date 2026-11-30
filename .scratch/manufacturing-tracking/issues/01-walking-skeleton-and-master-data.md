# 01: Walking skeleton and master data

**What to build:** One `docker compose up` starts PostgreSQL, the Django + DRF backend and the Next.js frontend. An administrator can manage Routes, Steps (position, Capacity), Products, Resources (type, unit, On Hand) and Standard Consumption in Django Admin. The master data for the two seed Products is loaded automatically. The frontend shows the app shell (side navigation: Production Board, Orders, Resources) and the Production Board lists the Step columns of the selected Product's Route, read from the API. Sets up the API-level pytest harness that every later ticket uses. See the spec in `.scratch/manufacturing-tracking/spec.md` and ADR 0001.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [x] `docker compose up` on a clean checkout starts all three services; migrations and the master-data seed run automatically
- [x] Django Admin manages Route, Step, Product, Resource and Standard Consumption; Step position is unique per Route; Capacity is a positive integer
- [x] Seed: Patient-Specific Implant and Surgical Guide with the Routes, Resources and Standard Consumption from the spec
- [x] `GET /api/products/` returns each Product with its Route's Steps in order, with Capacity
- [x] pytest runs against a real PostgreSQL test database through the DRF API client; a first API test passes
- [x] Frontend shell with navigation; the Production Board shows the Step columns for a selectable Product
