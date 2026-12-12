# Test report

Verified on 12 December 2026 with Python 3.12.16, MySQL 8.4.13, and Node.js 24.21.0.

| Check | Result |
| --- | --- |
| FastAPI API tests | 48 passed, including MySQL integration |
| Backend statement coverage | 97% across `app/` |
| React and Vitest tests | 13 passed |
| Ruff | Passed |
| TypeScript check and Vite production build | Passed |
| Alembic migration state and schema drift | Head `004_booking_request_key`, no pending schema operations |

The API tests exercised protected endpoints, administrator permissions, unique codes, event search, whole-ticket validation, and the exact start-time boundary. Concurrent MySQL requests verified that purchases cannot oversell, retries return the same booking, and repeated cancellations return seats only once. The suite verifies rejection of stale quotes and safe validation responses. The migration preserved the existing development bookings.

The frontend tests exercised registration, sign-in, filters, ticket selection, disabled booking buttons, cancellation, and administrator forms. Additional tests covered date precision, confirming an updated quote, recovering an uncertain booking, and showing removed events in booking history.

A live Edge run against React, FastAPI, and MySQL covered registration, combined filters, buying two tickets, cancellation and seat restoration, and administrator create, edit, seat addition, and deletion. The mobile layout fit a 390 px viewport without horizontal overflow. Screenshots in [the README](../README.md#screenshots) came from that run.

A second live run changed the ticket price after the booking dialog opened, dropped the successful booking response, and reloaded the browser. The retry recovered the same booking. The run also verified the removed-event notice, cancellation of that booking, and a password validation response without the submitted value.

The [README](../README.md#tests) lists the commands for reproducing the automated checks.
