# Changelog

Notable changes to this project, following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed
- Repository split into `backend/` (application and tests), `infra/` (Docker) and `docs/`. An existing `.env` belongs in `backend/`.
- Django apps moved under `backend/apps/`, shared code under `backend/core/`. App labels and database tables are unchanged.
- Settings split into `config.settings.development`, `production` and `test`. The `DEBUG` variable is no longer read.
- Requirements split into `requirements/base.txt`, `development.txt` and `production.txt`.
- Development and tests use PostgreSQL, started with `make db-up`, instead of SQLite. To keep using data from an old `db.sqlite3`, export it with `dumpdata` first.
- `psycopg` 3 replaces `psycopg2`.
- Django upgraded from 5.1.6 to 5.2 LTS.
- Docker: settings passed with `docker run -e` are respected, the web process no longer runs as root, uploads are stored in the `/data` volume, and logs go to `docker logs`.
- All Docker files moved to `infra/docker/`. Build with `docker build -f infra/docker/Dockerfile .` from the repository root.
- Python code formatted with Ruff.
- Documentation reorganised by topic and corrected where it described features that do not exist yet.

### Fixed
- Vulnerability status history records the real previous status.

### Security
- `SECRET_KEY` has no production default; the Docker image generates one per installation.
- New Docker installations get a random administrator password instead of `admin123`. Existing installations keep their password: change it if it is still `admin123`.

### Added
- Continuous integration, Ruff linting, `docker-compose.yml`, `Makefile`, and tests for pages and the vulnerability workflow.
