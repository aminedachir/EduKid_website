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

## Tests

    cd backend
    source .venv/bin/activate
    pip install -r requirements-dev.txt
    python -m pytest
