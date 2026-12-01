# Adding a slice (a feature)

A slice is what one user story needs, kept in one folder. `features/centres` (API) and `ui/centres`
(UI) are the worked example: copy their shape.

## API: `api/heatshield_api/features/<slice>/`

1. `models.py`: SQLAlchemy models (`class Booking(db.Model)`). Then create a migration from the
   `api` folder: `flask --app heatshield_api db migrate -m "add bookings"` (with `HEATSHIELD_ENV=development`).
   The file is named automatically as `YYYY_MM_DD_<revision>_add_bookings.py`. Read it, then run
   `python heatshield_execute.py migrate`. Commit the migration with the model.
2. `routes.py`: `create_blueprint()` returning a `flask_smorest.Blueprint` (not Flask's), so the route
   appears in `/docs`. Describe the reply with a marshmallow schema in `schemas.py`, add
   `@bp.doc(security=AUTH_REQUIRED)` and one `@bp.alt_response(<status>, schema=ApiErrorSchema, ...)` per
   error status the route can return (see `features/centres/routes.py`). Guard each route with
   `@require_actor()` (any signed-in user) or `@require_actor(staff=True)` (anything that changes
   records). `current_actor()` tells you who is calling, for the audit trail.
3. Raise errors from `shared/errors.py` (`ValidationError`, `NotFoundError`, `ConflictError`...)
   instead of building error responses. Reuse `shared/validation.py` for input.
4. Put rules that are not HTTP (capacity checks, status changes) in a `service.py` so they can be
   tested directly.
5. Export the public names in `__init__.py` and register the blueprint in `app.py` with
   `api.register_blueprint(...)`. A Flask `app.register_blueprint(...)` also works, but the route is then
   missing from the description and `api/tests/test_openapi.py` fails until you document it.
6. Tests in `api/tests/test_<slice>.py`. Fixtures: `client`, `staff`, `non_staff` (see `conftest.py`).

Rules (checked by `api/tests/test_architecture.py`): use other slices only through their package
(`from heatshield_api.features.centres import Centre`), and only `routes.py` imports Flask.

## UI: `ui/<slice>/`

1. `python manage.py startapp <slice>` and give it a `urls.py`. That is all the registration it
   needs: any `ui/<folder>` with a `urls.py` is installed, routed, given its nav link, checked by the
   architecture test and measured by coverage (ADR-013). You change no shared file. Never name an app after a library (`requests`, `django`, `flask`...): it would hide that
   library from the whole UI.
2. In `urls.py`, set `app_name = "<slice>"`, `url_prefix = "<slice>/"` and, if it needs a nav link,
   `nav = NavLink("Bookings", "bookings:list", staff_only=True)` (from `core.navigation`). Use short
   URL names (`list`, `detail`), so links read `{% url 'bookings:detail' booking.id %}`. A
   `staff_only` link is only hidden: the views must still refuse non-staff.
3. `client.py`: functions calling `core.api.call(..., user=request.user)`. Views never use `requests`.
4. Views use `@login_required`. Templates extend `core/base.html`.
5. Tests in `<slice>/tests.py`, patching `<slice>.views.client.<function>`.

## Before opening a pull request

Run `python heatshield_execute.py check`, fill in the PR template, link the Trello card, and ask a
teammate to review. Naming rules for branches, commits, migrations and code are in `docs/CONVENTIONS.md`.
