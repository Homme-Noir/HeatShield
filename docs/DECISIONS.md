# Architecture decisions

Short records of why the scaffold is built this way. Add new ones at the end; never edit an
accepted one, supersede it with a new entry instead.

## ADR-001 Flask owns HeatShield data; Django owns user accounts
The brief requires a Flask REST API and a Django UI. Flask holds all HeatShield records (centres,
requests, bookings, suggestions, audit) in its SQLite database. Django holds only user accounts and
sessions in its own SQLite file, using `django.contrib.auth`. Django never opens the Flask database.
One owner for each kind of data keeps the business rules in one place.
Cost: two databases and two migration tools (`flask db` and `manage.py migrate`).

## ADR-002 SQLAlchemy with Flask-Migrate
The brief requires a relational schema and migrations, and bookings need joins and counts against
centre capacity. Flask-SQLAlchemy models plus Flask-Migrate (Alembic) give versioned migrations
and readable queries. A test fails if a model changes without a migration.

## ADR-003 Django calls Flask on the signed-in user's behalf
Each API call carries a shared service token (proving it comes from our Django UI) plus the user's
name and role (`staff` or `user`). Flask returns 401 if the token or user is missing and 403 when a
staff-only route is called by a non-staff user, and it knows who acted for the audit trail.
Risk: anyone holding the service token can claim to be any user, so it lives only in environment
variables and production refuses weak or default tokens. Acceptable for a prototype; a real system
would use signed per-user tokens.

## ADR-004 Vertical slices
Code is grouped by feature (`features/<slice>` in the API, one Django app per feature in the UI)
so teammates working on different stories rarely touch the same files. Slices may use the shared
kernel and other slices' public packages only. Tests enforce this.
Cost: a little repetition between slices.

## ADR-005 Scope of the scaffold
The scaffold holds only what the brief lists for a starter: staff authentication, one example API
call, one test of each kind, fictional seed data and run instructions.
Sprint features are left to the sprints so that each team member's contribution is their own.

## ADR-006 Light quality gates
CI runs ruff (lint and format), the tests with a coverage report (fails under 80%), and pip-audit.
Type checking is available (`python heatshield_execute.py typecheck`) but not enforced, so it never
blocks a teammate.

## ADR-007 A Python task runner instead of a Makefile
`heatshield_execute.py` runs setup, servers, tests and checks for both apps. It replaces a Makefile
because Make is not installed on Windows by default and its syntax is unfamiliar to a Python team.
`manage.py` was not enough on its own: it only runs Django commands, not Flask, pytest or ruff. The
script uses only the standard library and calls every tool as `python -m <tool>`, so it always uses
the active virtual environment. CI runs `python heatshield_execute.py check`, the same as people do.
Cost: about 150 lines of code to maintain, covered by tests in `tests/`.

## ADR-008 Naming conventions
Agreed names are recorded in `docs/CONVENTIONS.md` and checked by tests where possible (migration file
names, a single migration head, slice import rules). Notable choices: the support requests slice is
`support_requests` so it can never hide the `requests` library; custom HTTP headers start with
`HeatShield-` rather than the discouraged `X-` prefix; roles are `staff` and `non_staff`.

## ADR-009 Role names (corrects ADR-003)
ADR-003 says the roles are `staff` and `user`. The code, the tests and ADR-008 use `staff` and `non_staff`,
and the API rejects any other role with 401. `non_staff` is the name to use. ADR-003 is otherwise unchanged.

## ADR-010 The API is described with OpenAPI (flask-smorest)
The brief asks for documentation written as the API is built, shown in Swagger UI. flask-smorest builds the
OpenAPI description from the same blueprints, schemas and decorators the routes use, so the description cannot
list a route that does not exist, and a test fails if a route is missing from it. The description and `/docs`
are served only in development unless `HEATSHIELD_API_DOCS=1`, because an unauthenticated list of every
endpoint is not something production needs. Swagger UI loads from a CDN, so `/docs` alone has a looser
Content-Security-Policy; every other route keeps `default-src 'none'`.
Cost: one more dependency, and routes use flask-smorest's `Blueprint` plus a schema class.

## ADR-011 HTTPS outside development
Outside development the UI redirects HTTP to HTTPS and sends HSTS (one hour at first, to be raised once HTTPS is
proven). Cookies were already secure outside development. The UI does not serve TLS itself: a proxy does, and
`HEATSHIELD_UI_BEHIND_PROXY=1` tells Django to trust its `X-Forwarded-Proto` header. The Flask API is meant to
sit on a private network or behind the same proxy; the UI-to-API call uses whatever URL `HEATSHIELD_UI_API_URL` gives.

## ADR-012 CI type-checks and tests the oldest and newest supported Python (supersedes part of ADR-006)
ADR-006 kept mypy out of CI so it would never block a teammate. In practice a model added without the
`# type: ignore[name-defined,misc]` that `centres/models.py` uses passed CI and broke `typecheck` for everyone
afterwards. `check` (and so CI) now runs mypy on the API. CI also runs on Python 3.10 and 3.12, because the
README promises 3.10 or newer but CI only tried 3.12. The rest of ADR-006 stands.
Cost: a type error now fails a pull request; CI takes two runs instead of one.

## ADR-013 UI feature apps are found from their folders (refines ADR-004)
ADR-004 aimed for teammates rarely touching the same files, but every new Django app had to be added
to five shared places (`INSTALLED_APPS`, `heatshield_ui/urls.py`, the nav in `base.html`, the
architecture test's app list and the coverage source list). Every pair of open UI branches therefore
conflicted, and each merge forced the other branches to be updated again (seen with #12, #15, #16).
A hand-kept list in one file would still conflict whenever two branches add an app at the same spot.
Now `heatshield_ui/features.py` treats every `ui/<folder>` with a `urls.py` (except `core` and
`heatshield_ui`) as a feature app. Settings, routes, the nav bar and the architecture test use that
list; each app's `urls.py` declares its own `url_prefix` and optional `nav` link; coverage measures
the whole `ui` folder. Adding an app changes no shared file.
Cost: what is installed is decided by folders rather than written out, so it is one step less
obvious, and a half-built app folder with a `urls.py` is installed straight away. Tests check that
every app declares its name and prefix and that prefixes do not clash. The API's `app.py` still
registers blueprints by hand; slices are added there rarely enough not to need this yet.
