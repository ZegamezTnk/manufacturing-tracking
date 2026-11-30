# Django REST backend with a separate Next.js frontend

The prototype is split into a Django + Django REST Framework backend (PostgreSQL) and a Next.js + TypeScript frontend, run together with `docker compose`, rather than a single full-stack framework. A single stack would be less setup for a prototype, but this split matches the stack of the role the assignment is for, keeps every business rule (state transitions, capacity, stock reservation) on the server behind one REST API, and gives master data an admin UI for free via Django Admin.
