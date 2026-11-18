# HeatShield

Team starter for COM6402 Agile Programming (Group 5). A Flask REST API owns the HeatShield data,
a Django UI handles sign-in and calls the API on the user's behalf, and both use SQLite with
migrations. This is a **scaffold**: it gives the team login, one worked example and the tooling.
The user stories (US04 onwards) are built in the Sprints.

```
Browser -> Django UI :8000 (accounts, sessions)  --HTTP + service token + user/role-->  Flask API :5000 -> SQLite
```

## Where this code came from

The scaffold was generated with AI assistance (Claude) for the team, then reviewed and tested
before Sprint 1. It is supplied code, not anyone's Sprint contribution: credit for Sprint work
comes from commits and pull requests after it. See the AI-use register for details.

## Run it locally

Needs Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
make setup        # creates both databases and loads fictional data and demo accounts
make run-api      # terminal 1: http://127.0.0.1:5000/health
make run-ui       # terminal 2: http://127.0.0.1:8000
```

No `make` (for example on Windows)? Run the commands listed under each target in the `Makefile`.

Demo accounts (local development only, all data fictional):

| Username | Password | Role |
|---|---|---|
| `coordinator` | `coordinator-demo-pass` | staff |
| `volunteer` | `volunteer-demo-pass` | user (not staff) |

## What is already here

| Area | Provided |
|---|---|
| Staff authentication | Django accounts with seeded staff and non-staff users; sign in and out |
| API access control | `@require_actor()` and `@require_actor(staff=True)`: 401 without valid credentials, 403 for non-staff |
| Example API call | `GET /centres` (Flask) shown on the Cooling centres page (Django) |
| Data | `centres` table with a migration; five fictional centres, one closed and one with only 2 places |
| Tests | API (pytest), UI (Django test runner), a live Django-to-Flask test, migration checks, slice-rule checks |
| Shared helpers | JSON errors (`shared/errors.py`), input validation, request helpers |
| Templates | Pull request template, AI decision-record template (`docs/`) |

Empty slice folders mark where the stories go: `features/requests` (US04a, US05a),
`features/bookings` (US04b, US08d, US10f, Sprint 2 closure), `features/suggestions` (US08, US10),
`features/audit` (US06b). How to build one: `docs/ADDING_A_SLICE.md`.

## API

| Method and path | Access | What it does |
|---|---|---|
| `GET /health` | anyone | liveness check, `{"status": "ok"}` |
| `GET /centres` | signed-in user | list centres: `id`, `name`, `area`, `capacity`, `is_open` |

Errors are JSON: `{"error": "message"}` with status 400 (bad input), 401 (not signed in), 403 (not
staff), 404, 409 (conflict), 413 (body over 64 KB) or 500. Every call except `/health` needs:

| Header | Value |
|---|---|
| `X-Service-Token` | the shared service token (Django sends it) |
| `X-Actor` | username of the signed-in user |
| `X-Actor-Role` | `staff` or `user` |

## Quality checks

| Command | What it does |
|---|---|
| `make test` | all tests |
| `make coverage` | tests plus coverage report (fails under 80%) |
| `make lint` / `make format` | ruff checks / auto-fix and format |
| `make audit` | known vulnerabilities in runtime dependencies |
| `make check` | lint, coverage and audit: the same as CI on every pull request |
| `make typecheck` | optional mypy run |

## Settings

Outside local development both apps refuse to start with missing or weak secrets.

| Variable | Used by | Notes |
|---|---|---|
| `HEATSHIELD_SERVICE_TOKEN` | API and UI | same value in both; 16+ characters in production |
| `HEATSHIELD_ENV` | API | `development` allows the dev token; anything else is production |
| `HEATSHIELD_DATABASE_URL` | API | default `sqlite:///api/instance/heatshield.sqlite3` |
| `HEATSHIELD_UI_SECRET` | UI | 32+ characters unless `HEATSHIELD_UI_DEBUG=1` |
| `HEATSHIELD_UI_DEBUG` | UI | `1` for local development |
| `HEATSHIELD_API_URL` | UI | default `http://127.0.0.1:5000` |
| `HEATSHIELD_UI_DB` | UI | default `ui/ui.sqlite3` |
| `HEATSHIELD_UI_HOSTS` | UI | comma list, default `localhost,127.0.0.1` |
| `HEATSHIELD_SEED_PASSWORD` | UI | password for seeded accounts when not in debug mode |

## Layout

```
api/heatshield_api/app.py        wires settings, database, errors and every slice's blueprint
api/heatshield_api/shared/       db, errors, validation, security (actor and 401/403), http helpers
api/heatshield_api/features/     one folder per slice; centres is the worked example
api/migrations/                  Alembic migrations (flask db ...)
api/tests/                       pytest
ui/core/                         api.py (the only HTTP caller), base and error templates
ui/accounts/                     sign in/out, seed_users command
ui/centres/                      worked example page
ui/heatshield_ui/                settings, urls, project-wide and integration tests
docs/                            decisions (ADRs), adding a slice, AI decision-record template
```

## Known limits

- The service token lets the UI act as any user (ADR-003). Keep it out of the repository.
- No login throttling yet, and no HTTPS. Put the apps behind a proxy before any real use.
- Seed data and accounts are fictional and for local use only.
