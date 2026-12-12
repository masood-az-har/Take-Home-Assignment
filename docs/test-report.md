# Test report

Verified on 12 December 2026 with Python 3.12.16, MySQL 8.4.13, and Node.js 24.21.0.

| Check | Result |
| --- | --- |
| FastAPI and MySQL integration tests | 40 passed |
| Backend statement coverage | 97% across `app/` |
| React and Vitest tests | 10 passed |
| Ruff | Passed |
| TypeScript check and Vite production build | Passed |
| Alembic migration state and schema drift | Head `003_bookings`, no pending schema operations |

The API tests exercised protected endpoints, administrator permissions, unique codes, event search, whole-ticket validation, and the exact start-time boundary. Concurrent MySQL requests verified that purchases cannot oversell and repeated cancellations return seats only once. Booking totals survived event price changes, and deletion preserved booking records.

The frontend tests exercised registration, sign-in, filters, ticket selection, disabled booking buttons, cancellation, and administrator forms. Additional date tests covered the end of the selected day and the preservation of existing timestamp precision when editing other fields.

A live Edge run against React, FastAPI, and MySQL covered registration, combined filters, buying two tickets, cancellation and seat restoration, and administrator create, edit, seat addition, and deletion. The mobile layout fit a 390 px viewport without horizontal overflow. Screenshots in [the README](../README.md#screenshots) came from that run.

The [README](../README.md#tests) lists the commands for reproducing the automated checks.
