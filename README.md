# EduKid

Requirements: Node.js 20+ and Python 3.10+.

## Backend (terminal 1)

    cd backend
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    sed -i "s/^JWT_SECRET_KEY=.*/JWT_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')/" .env
    flask --app wsgi db upgrade
    flask --app wsgi run --port 5000

Health check: http://127.0.0.1:5000/api/v1/health

## Frontend (terminal 2)

    cd frontend
    npm ci
    npm run dev

Open http://localhost:5173

The local database is SQLite (backend/instance/edukid.db).
For production, set APP_ENV, DATABASE_URL and CORS_ORIGINS (see backend/.env.example).

## Upgrading an existing SQLite database

Stop the backend first. Use this instead of `flask db upgrade`: it backs the database
up to `backend/instance/backups/`, rehearses on a copy and compares every row.

    cd backend
    source .venv/bin/activate
    python scripts/safe_upgrade.py            # rehearsal only, changes nothing
    python scripts/safe_upgrade.py --apply    # upgrade

For PostgreSQL, back up with `pg_dump`, then run `flask --app wsgi db upgrade`.

## Signing in

- Admin, hospital and teacher accounts: email and password.
- Children: username and password (3 to 32 characters: a-z, 0-9, dot, underscore,
  hyphen; not case-sensitive). The hospital chooses the username.
- Children that existed before this change are named `child<user id>`.

The access token stays in memory and the refresh token in `sessionStorage`.

## Tests

    cd backend
    source .venv/bin/activate
    pip install -r requirements-dev.txt
    python -m pytest
