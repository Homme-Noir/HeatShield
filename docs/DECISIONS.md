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
