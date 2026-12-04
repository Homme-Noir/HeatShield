# HeatShield

HeatShield – AI-Assisted Heatwave Support Coordination System | COM6402 Agile Programming Group Project

```
Browser -> Django UI :8000 (accounts, sessions)  --HTTP + service token + user/role-->  Flask API :5000 -> SQLite
```

## Where this code came from

The scaffold was generated with AI assistance (Claude) for the team, then reviewed and tested
before Sprint 1. It is supplied code, not anyone's Sprint contribution: credit for Sprint work
comes from commits and pull requests after it. See the AI-use register for details.

## Run it locally

Needs Python 3.10 or newer (CI tests 3.10 and 3.12).

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python heatshield_execute.py setup   # creates both databases, loads fictional data and demo accounts
python heatshield_execute.py run     # API on http://127.0.0.1:5000, UI on http://127.0.0.1:8000
```

`python heatshield_execute.py` on its own lists every task. Tasks can be chained, for example
`python heatshield_execute.py lint test`; it stops at the first one that fails. The script uses
only the Python standard library, so it works the same on Windows, macOS and Linux.

Demo accounts (local development only, all data fictional):

| Username      | Password                | Role      |
| ------------- | ----------------------- | --------- |
| `coordinator` | `coordinator-demo-pass` | staff     |
| `volunteer`   | `volunteer-demo-pass`   | non-staff |

## What is already here

| Area                 | Provided                                                                                                |
| -------------------- | ------------------------------------------------------------------------------------------------------- |
| Staff authentication | Django accounts with seeded staff and non-staff users; sign in and out                                  |
| API access control   | `@require_actor()` and `@require_actor(staff=True)`: 401 without valid credentials, 403 for non-staff   |
| Example API call     | `GET /centres` (Flask) shown on the Cooling centres page (Django)                                       |
| Data                 | `centres` table with a migration; five fictional centres, one closed and one with only 2 places         |
| Tests                | API (pytest), UI (Django test runner), a live Django-to-Flask test, migration checks, slice-rule checks |
| Shared helpers       | JSON errors (`shared/errors.py`), input validation, request helpers                                     |
| Team conventions     | Pull request template (`.github/`), naming rules (`docs/CONVENTIONS.md`)                                |

Empty slice folders mark where the stories go: `features/support_requests` (US04a, US05a),
`features/bookings` (US04b, US08d, US10f, Sprint 2 closure), `features/suggestions` (US08, US10),
`features/audit` (US06b). How to build one: `docs/ADDING_A_SLICE.md`.

## API

| Method and path | Access         | What it does                                              |
| --------------- | -------------- | --------------------------------------------------------- |
| `GET /health`   | anyone         | liveness check, `{"status": "ok"}`                        |
| `GET /openapi.json`, `GET /docs` | anyone (development, or `HEATSHIELD_API_DOCS=1`) | OpenAPI description and Swagger UI |
| `GET /centres`  | signed-in user | list centres: `id`, `name`, `area`, `capacity`, `is_open` |
| `GET /availability` | staff | each centre plus `booked`, `remaining`, `can_book` (US07b) |
| `GET /support-requests/counts` | staff | `outstanding`, `completed`, `total` (US07b) |

The description is built from the code (flask-smorest), so it lists every documented route with its
schemas, status codes and required headers. Open `http://127.0.0.1:5000/docs` while the API runs in
development. Swagger UI loads its files from a CDN, so it needs internet access. In Swagger UI, press
"Authorize" and fill in the three headers below to try a route.

Errors are JSON: `{"error": "message"}` with status 400 (bad input), 401 (not signed in), 403 (not
staff), 404, 409 (conflict), 413 (body over 64 KB) or 500. Every call except `/health` needs:

| Header                     | Value                                      |
| -------------------------- | ------------------------------------------ |
| `HeatShield-Service-Token` | the shared service token (Django sends it) |
| `HeatShield-Actor`         | username of the signed-in user             |
| `HeatShield-Actor-Role`    | `staff` or `non_staff`                     |

## Quality checks

| Command                                           | What it does                                                   |
| ------------------------------------------------- | -------------------------------------------------------------- |
| `python heatshield_execute.py test`               | all tests                                                      |
| `python heatshield_execute.py coverage`           | tests plus coverage report (fails under 80%)                   |
| `python heatshield_execute.py lint`               | ruff checks; `format` auto-fixes and formats                   |
| `python heatshield_execute.py audit`              | known vulnerabilities in runtime dependencies                  |
| `python heatshield_execute.py check`              | lint, typecheck, coverage and audit: the same as CI on every pull request |
| `python heatshield_execute.py typecheck`          | mypy on the API (part of `check`)                              |
| `python heatshield_execute.py migrate` / `seed`   | apply migrations / load seed data only                         |
| `python heatshield_execute.py run-api` / `run-ui` | start one server only                                          |

## Settings

Outside local development both apps refuse to start with missing or weak secrets.

| Variable                   | Used by    | Notes                                                                            |
| -------------------------- | ---------- | -------------------------------------------------------------------------------- |
| `HEATSHIELD_SERVICE_TOKEN` | API and UI | same value in both; 16+ characters in production                                 |
| `HEATSHIELD_ENV`           | API and UI | `development` for local work (dev defaults allowed); anything else is production |
| `HEATSHIELD_API_DOCS`      | API        | `1` serves `/docs` and `/openapi.json` outside development (off by default)      |
| `HEATSHIELD_DATABASE_URL`  | API        | default `sqlite:///api/instance/heatshield.sqlite3`                              |
| `HEATSHIELD_UI_SECRET`     | UI         | 32+ characters unless `HEATSHIELD_ENV=development`                               |
| `HEATSHIELD_UI_BEHIND_PROXY` | UI       | `1` when a proxy ends HTTPS and sets `X-Forwarded-Proto` (production only)        |
| `HEATSHIELD_UI_API_URL`    | UI         | where the UI finds the API, default `http://127.0.0.1:5000`                      |
| `HEATSHIELD_UI_DB`         | UI         | default `ui/ui.sqlite3`                                                          |
| `HEATSHIELD_UI_HOSTS`      | UI         | comma list, default `localhost,127.0.0.1`                                        |
| `HEATSHIELD_SEED_PASSWORD` | UI         | password for seeded accounts when not in debug mode                              |

## Layout

```
api/heatshield_api/app.py        wires settings, database, errors and every slice's blueprint
api/heatshield_api/shared/       db, errors, validation, security (actor and 401/403), http helpers
api/heatshield_api/features/     one folder per slice; centres is the worked example
api/migrations/                  Alembic migrations, named YYYY_MM_DD_<revision>_<message>.py
api/tests/                       pytest
ui/core/                         api.py (the only HTTP caller), base and error templates
ui/accounts/                     sign in/out, seed_users command
ui/centres/                      worked example page
ui/heatshield_ui/                settings, urls, project-wide and integration tests
docs/                            decisions (ADRs), adding a slice, naming conventions
heatshield_execute.py            task runner: setup, run, test, check ...
tests/                           tests for the task runner
```

## Known limits

- The service token lets the UI act as any user (ADR-003). Keep it out of the repository.
- No login throttling yet.
- Outside development the UI redirects to HTTPS and sends HSTS, but it does not serve TLS itself: put it
  behind a proxy that does, and set `HEATSHIELD_UI_BEHIND_PROXY=1`. The UI calls the API over the URL in
  `HEATSHIELD_UI_API_URL`; use an `https://` URL (or a private network) for it in production.
- Not every route is documented yet: a test fails when one is missing from the OpenAPI description.
- Seed data and accounts are fictional and for local use only.
