# Run from the repository root with the virtual environment active.
export COVERAGE_FILE := $(CURDIR)/.coverage
DEV_API := HEATSHIELD_ENV=development FLASK_APP=heatshield_api
DEV_UI := HEATSHIELD_UI_DEBUG=1
UI_APPS := core,accounts,centres,heatshield_ui

.PHONY: setup migrate seed run-api run-ui test coverage lint format typecheck audit check

setup: migrate seed            ## first run: build both databases and load fictional data
migrate:
	cd api && $(DEV_API) flask db upgrade
	cd ui && $(DEV_UI) python manage.py migrate
seed:
	cd api && $(DEV_API) flask seed
	cd ui && $(DEV_UI) python manage.py seed_users
run-api:
	cd api && $(DEV_API) flask run --port 5000 --debug
run-ui:
	cd ui && $(DEV_UI) python manage.py runserver 8000

test:
	python -m pytest
	cd ui && python manage.py test
coverage:
	coverage erase
	coverage run --source=api/heatshield_api -m pytest
	cd ui && coverage run --append --rcfile=../pyproject.toml --source=$(UI_APPS) manage.py test
	coverage report
lint:
	ruff check .
	ruff format --check .
format:
	ruff check --fix .
	ruff format .
typecheck:                     ## optional, not run in CI
	mypy
audit:
	pip-audit -r requirements.txt
check: lint coverage audit     ## what CI runs
