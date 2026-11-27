# Warehouse Management System — API

Django REST Framework backend for the 5×5 Warehouse Management System.

## Supported Runtime
- Python **3.11+** (verified on Python 3.12)

## Local Setup & Run

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate --noinput
```

### Seeding Demo Data
Set disposable credentials in your shell (never commit real passwords):

```bash
export EVAL_ADMIN_USERNAME=demo_admin
export EVAL_ADMIN_PASSWORD="<disposable-password>"
export EVAL_AUDITOR_USERNAME=demo_auditor
export EVAL_AUDITOR_PASSWORD="<disposable-password>"
export EVAL_TECHNICIAN_USERNAME=demo_technician
export EVAL_TECHNICIAN_PASSWORD="<disposable-password>"

python manage.py seed_demo
```

`seed_demo` is idempotent: re-running it updates demo account credentials/roles without duplicating users or wiping existing warehouse pallets.

### Start Server

```bash
python manage.py runserver 127.0.0.1:8000 --noreload
```

## Environment Variables
- `SQLITE_PATH`: Path to SQLite database file (used in local evaluation).
- `DATABASE_URL`: PostgreSQL connection string for hosted deployment (overrides `SQLITE_PATH` when set).
- `DJANGO_SECRET_KEY`: Secret key for signing tokens/sessions.
- `DJANGO_DEBUG`: `True` or `False` (default `False`).
- `DJANGO_ALLOWED_HOSTS`: Comma-separated hostnames.
- `CORS_ALLOWED_ORIGINS`: Comma-separated frontend origins.
- `EVAL_ADMIN_USERNAME`, `EVAL_ADMIN_PASSWORD`, `EVAL_AUDITOR_USERNAME`, `EVAL_AUDITOR_PASSWORD`, `EVAL_TECHNICIAN_USERNAME`, `EVAL_TECHNICIAN_PASSWORD`: Demo credentials consumed by `seed_demo`.

## Key Endpoints
- `GET /health/` — Unauthenticated readiness check.
- `POST /api/auth/login/` — JWT login returning `access`, `refresh`, and `user`.
- `GET /api/warehouse/map/` — 25 grid locations + summary counts.
- `POST /api/warehouse/load/` — Technician/Admin: load pallet into storage.
- `POST /api/warehouse/unload/` — Technician/Admin: unload pallet via A1.
- `GET /api/shuttle/` — Shuttle status & battery.
- `GET /api/auditor/dashboard/` — Auditor/Admin: counts, 7-day history, active pallets.
- `GET/POST /api/users/`, `PATCH/DELETE /api/users/<id>/`, `POST /api/users/<id>/reset-password/` — Admin user management.
