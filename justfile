# Task runner: https://github.com/casey/just

# List all the justfile recipes.
help:
    just --list --list-prefix 'just '

# Install the dependencies and the browser of the tests.
install:
    uv sync --dev
    uv run playwright install chromium

# Lint the code with Ruff.
lint:
    uv run ruff format --check .
    uv run ruff check .

# Format the code with Ruff.
format:
    uv run ruff check . --fix
    uv run ruff format .

# Run tests with pytest, e.g. `just test --headed`.
test *args:
    uv run pytest {{ args }}

# Run the tests of the published Sites Conformes, in an environment of its own.
test-sites-conformes *args:
    uv run --isolated --no-project --with-editable . --with "sites-conformes>=4.4" --with pytest-django --with pytest-playwright pytest --ds=wagtail_block_dnd.test.sites_conformes_settings tests/test_sites_conformes.py {{ args }}

# Run the test project at http://localhost:8000/admin/ (admin / admin) to try the package.
demo:
    uv run ./testmanage.py migrate
    DJANGO_SUPERUSER_PASSWORD=admin uv run ./testmanage.py createsuperuser --noinput --username admin --email admin@example.com || true
    uv run ./testmanage.py runserver
