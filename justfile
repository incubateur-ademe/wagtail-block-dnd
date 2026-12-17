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

# Needs a clean main and the GitHub CLI (`gh auth login`).
# Release to GitHub, which publishes to PyPI: `just release 0.1.0` or `just release patch|minor|major`.
release version:
    #!/usr/bin/env bash
    set -euo pipefail
    test "$(git branch --show-current)" = main || { echo "Release from main." >&2; exit 1; }
    test -z "$(git status --porcelain)" || { echo "Commit your changes first." >&2; exit 1; }
    git pull --ff-only
    case "{{ version }}" in
        major|minor|patch) uv version --bump "{{ version }}" ;;
        *) uv version "{{ version }}" ;;
    esac
    version=$(uv version --short)
    notes=$(mktemp)
    uv run python scripts/release_notes.py "$version" > "$notes"
    git commit -am "Release v$version"
    git push
    # Creates the v$version tag on GitHub; publishing the release runs publish.yml.
    gh release create "v$version" --title "v$version" --notes-file "$notes" --target "$(git rev-parse HEAD)"
    git fetch --tags
