# 12: End-to-end happy path (optional, if time allows)

**What to build:** One Playwright test drives the real UI: create and release an Order, Start and Complete it through every Step of its Route, and see it become Completed, with its Order Events on the detail page.

**Blocked by:** 05 (Complete Step with Actual Consumption)

**Status:** ready-for-agent

- [ ] The test runs against the docker compose stack with a clean database
- [ ] Covers create and release, then Start and Complete at each Step, ending Completed; checks the board and the detail page
- [ ] A single command runs it, documented in the README
