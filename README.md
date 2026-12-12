# Doorlight

Doorlight is an event ticket booking app for the Incubyte TDD assessment. Customers can register, find upcoming events, reserve seats, and cancel eligible bookings. Administrators can create, edit, and delete events and add seats.

The frontend uses React, TypeScript, Vite, and Tailwind CSS. The API uses FastAPI, SQLAlchemy, Alembic, and MySQL 8.4.

## Run locally

Install Python 3.12, Node.js 22.12 or newer, and Docker with Compose. Open the repository folder in VS Code.

1. From a fresh checkout, copy `.env.example` to `.env`. Create the Python environment and install the backend dependencies.

   ```powershell
   Copy-Item .env.example .env
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

   Set `JWT_SECRET` in `.env` to the generated value. On macOS or Linux, use `cp`, `python3.12 -m venv .venv`, and `.venv/bin/python` in the commands below.

2. Start MySQL from the repository root. Compose binds MySQL to `127.0.0.1:3307` and initializes separate development and test databases.

   ```powershell
   docker compose up -d --wait db
   ```

3. In the backend terminal, apply the migrations and start the API. The demo seed and administrator command can each run independently.

   ```powershell
   cd backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m app.seed --demo
   ..\.venv\Scripts\python.exe -m app.seed --admin-email operator@example.com
   ..\.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --reload
   ```

   Use an email that has not been registered as a customer. The command prompts for the administrator password. Sign in with that account to see **Manage events**. Use **Create an account** in the app for a customer account.

4. In a second terminal from the repository root, install and start the frontend.

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

Open [the app](http://127.0.0.1:5173/) and [the API reference](http://127.0.0.1:8000/docs). For subsequent runs, VS Code's **Tasks: Run Task** menu has Doorlight tasks for the database, migrations, servers, and tests.

## API and booking behavior

| Method and path | Access and behavior |
| --- | --- |
| `POST /api/auth/register`, `POST /api/auth/login` | Register or sign in to receive a bearer token. |
| `GET /api/events` | List upcoming events. An administrator can use `include_past=true`. |
| `GET /api/events/search` | Filter upcoming events by `name`, `venue`, `category`, `date_from`, `date_to`, `price_min`, or `price_max`. Filters combine and range bounds are inclusive. |
| `POST /api/events`, `PUT /api/events/{id}`, `DELETE /api/events/{id}` | Administrator access. Create an event with initial seats, edit event details, or remove it from listings. |
| `POST /api/events/{id}/add-seats` | Administrator access. Send a positive whole number as `seats`. |
| `POST /api/events/{id}/book` | Send a positive whole number as `tickets`. The app also sends `expected_unit_price` and an `Idempotency-Key` header. |
| `GET /api/bookings/me`, `POST /api/bookings/{id}/cancel` | List your bookings or cancel an eligible booking you own. |

Event and booking routes require a bearer token. Tokens expire after two hours. Dates sent to the API need a UTC offset. The database stores UTC and the app displays dates in the device's local timezone. Prices use INR and the API returns decimal amounts as strings.

Booking and cancellation lock the event in MySQL so simultaneous requests cannot oversell or return seats twice. If the quoted price changes, the API returns `409` with the current price and the app asks the buyer to confirm again. Retrying a matching purchase with the same key returns its existing booking for that customer and event. The same key with different ticket details returns `409`. The app keeps uncertain attempts in the current tab so a reload can recover them.

Deleting an event hides it from new bookings and preserves existing booking records and the unique event code. My Bookings indicates that the organizer removed the event, and owners can still cancel before its start time. Validation responses include field errors while omitting submitted values.

## Tests

Run the API tests against the dedicated MySQL test database. The suite applies migrations and clears test records between cases. It checks the configured database name ends in `_test`.

```powershell
# From backend/
..\.venv\Scripts\python.exe -m pytest -q --cov=app --cov-report=term-missing
..\.venv\Scripts\python.exe -m ruff check .
```

```powershell
# From frontend/
npm test
npm run build
```

The [test report](docs/test-report.md) records the results. The Git history preserves separately run failing-test and passing-implementation commits, followed by refactoring where needed.

## Screenshots

![Upcoming events in Doorlight](docs/screenshots/explore.png)

[My bookings](docs/screenshots/my-bookings.png) · [Event management](docs/screenshots/manage-events.png) · [Mobile layout](docs/screenshots/explore-mobile.png)

## My AI Usage

OpenAI Codex helped interpret the requirements, draft and run the test-first changes, implement the backend and frontend, and verify the app in a browser. It also helped write the setup instructions and test report. AI-assisted commits carry the Codex co-author trailer, and the Codex conversation is in [`prompts/`](prompts/).

The test-first workflow made the suggested code easier to review in small changes. Checking against MySQL mattered for inventory locking, and checking the running app in a browser covered form behavior and mobile layout beyond the component tests.
