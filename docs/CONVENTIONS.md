# Naming conventions

Agreed for the HeatShield repository. Where a test enforces a rule, it says so.

## Words
- The product is **HeatShield** (one word, capital H and S) in prose, slides and the board.
  In code it is `heatshield` (packages: `heatshield_api`, `heatshield_ui`; env vars: `HEATSHIELD_...`).
- British spelling: **centre**, `Centre`, `centres`. Never `center`. In prose, "cooling space" and
  "cooling centre" mean the same thing; code uses `centre`.
- Support requests are `support_requests` in code (never `requests`, which is a library name).
- Roles are `staff` and `non_staff`.

## Python
- PEP 8: modules and functions `snake_case`, classes `PascalCase`, constants `UPPER_CASE`.
- Never name a module, package or Django app after a library (`requests`, `flask`, `django`, `http`...).
- Tests: `test_<what happens>`, for example `test_booking_at_closed_centre_is_409`.

## API (Flask)
- Paths are plural nouns in lowercase with hyphens: `/centres`, `/support-requests/<id>`.
- View functions are verb first: `list_centres`, `create_booking`.
- Custom headers start with `HeatShield-` (`HeatShield-Actor`), not `X-`.
- Every route is documented in the OpenAPI description: a `flask_smorest.Blueprint`, a schema class named
  `<Thing>Schema`, and `alt_response` for each error status.
- Tables are plural `snake_case` (`centres`); check constraints are `ck_<table>_<rule>`.

## UI (Django)
- One app per slice, named like the API slice (`centres`, `support_requests`, `bookings`).
- Every app sets `app_name`; URL names are short and namespaced: `centres:list`, `bookings:detail`.
- Templates live in `<app>/templates/<app>/<page>.html`. (`registration/login.html` is the name Django's
  login view expects.)

## Environment variables
- `HEATSHIELD_<NAME>` for settings both apps use (`HEATSHIELD_ENV`, `HEATSHIELD_SERVICE_TOKEN`) or that
  only the API uses (`HEATSHIELD_DATABASE_URL`).
- `HEATSHIELD_UI_<NAME>` for settings only the UI reads (`HEATSHIELD_UI_SECRET`, `HEATSHIELD_UI_API_URL`).
- `HEATSHIELD_ENV=development` is the one switch for local development in both apps.

## Migrations (checked by `api/tests/test_migrations.py`)
- Files are named `YYYY_MM_DD_<revision>_<message>.py`, for example
  `2026_11_18_4cce2e18746b_create_centres.py`. Alembic does this automatically (`alembic.ini`).
- Messages are short, lowercase and say what changed: `-m "add bookings"`.
- There must be exactly one migration head. If two people add migrations in parallel, the second
  to merge runs `flask --app heatshield_api db merge heads -m "merge"` before their PR is merged.

## Git
- Branch names are lowercase with hyphens: `feature/us04a-support-requests`, `fix/us04b-capacity-check`,
  `docs/api-routes`.
- Commit messages start with the story ID: `US04a: add support request model`.
- Pull request titles do the same and link the Trello card.
- Branch from `main` and open the pull request against `main`, never against another feature
  branch: a PR merged into a branch does not reach `main` (that is why #11 had to exist).
- A branch is finished when its PR is merged, not when it is pushed. Open the PR as soon as the
  story works, and merge `main` into your branch before asking for review if `main` has moved.
- Merged branches are deleted (GitHub can do this automatically: Settings → General → "Automatically
  delete head branches"). Their commits stay in `main`, and the PR page has a "Restore branch" button.
  Locally: `git fetch --prune`, then `git branch -d <branch>`.
