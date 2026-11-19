# Adding a slice (a feature)

A slice is what one user story needs, kept in one folder. `features/centres` (API) and `ui/centres`
(UI) are the worked example: copy their shape.

## API: `api/heatshield_api/features/<slice>/`

1. `models.py`: SQLAlchemy models (`class Booking(db.Model)`). Then create a migration:
   `cd api && HEATSHIELD_ENV=development FLASK_APP=heatshield_api flask db migrate -m "add bookings"`.
   Read the generated file, then run `make migrate`. Commit the migration with the model.
2. `routes.py`: `create_blueprint()` returning a Blueprint. Guard each route with
   `@require_actor()` (any signed-in user) or `@require_actor(staff=True)` (anything that changes
   records). `current_actor()` tells you who is calling, for the audit trail.
3. Raise errors from `shared/errors.py` (`ValidationError`, `NotFoundError`, `ConflictError`...)
   instead of building error responses. Reuse `shared/validation.py` for input.
4. Put rules that are not HTTP (capacity checks, status changes) in a `service.py` so they can be
   tested directly.
5. Export the public names in `__init__.py` and register the blueprint in `app.py`.
6. Tests in `api/tests/test_<slice>.py`. Fixtures: `client`, `staff`, `user` (see `conftest.py`).

Rules (checked by `api/tests/test_architecture.py`): use other slices only through their package
(`from heatshield_api.features.centres import Centre`), and only `routes.py` imports Flask.

## UI: `ui/<slice>/`

1. `python manage.py startapp <slice>`, then add it to `INSTALLED_APPS` and include its urls in
   `heatshield_ui/urls.py`.
2. `client.py`: functions calling `core.api.call(..., user=request.user)`. Views never use `requests`.
3. Views use `@login_required`. Templates extend `core/base.html`.
4. Tests in `<slice>/tests.py`, patching `<slice>.views.client.<function>`.

## Before opening a pull request

Run `make check`, fill in the PR template, link the Trello card, and ask a teammate to review.
