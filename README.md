# ⚙️ WMS Control — Django REST Framework API

> **The brain behind the 5×5 Warehouse Management System** — handling atomic pallet transfers, role-based access control, shuttle telemetry, 7-day occupancy snapshots, and an immutable movement audit trail.

---

## 🌐 Live Service & Repositories

| Resource | Link |
| --- | --- |
| **Live API (Render)** | https://iit-test-wms-api.onrender.com |
| **Health Check** | https://iit-test-wms-api.onrender.com/health/ |
| **Live UI (Cloudflare Pages)** | https://iit-test-wms-ui.pages.dev/ |
| **API Repository** | https://github.com/Omi811/IIT-Test-wms-api |
| **UI Repository** | https://github.com/Omi811/IIT-Test-wms-ui |

---

## ✨ What This API Guarantees
* **Zero Double-Loading:** `POST /api/warehouse/load/` and `POST /api/warehouse/unload/` run inside `transaction.atomic()` with `select_for_update()` row locks + a DB-level `OneToOneField` on `Location`.
* **`A1` Transfer-Point Guard:** Transfer dock `A1` can never hold stored pallets (`400 Bad Request`).
* **Real Backend RBAC:** Enforced via DRF permission classes (`IsAdminRole`, `IsTechnicianOrAdmin`, `IsAuditorOrAdmin`)—Auditors are strictly read-only (`403 Forbidden` on stock or user mutations).
* **Immutable `MovementLog`:** Every `LOAD` and `UNLOAD` logs who moved what, where, and when.
* **Idempotent Seeding:** `python manage.py seed_demo` safely sets up all 25 grid cells, `SHUTTLE-01`, 7-day history, and `EVAL_*` demo accounts without duplicating users or wiping existing pallets.

---

## 🛠️ Local Setup & Run

**Supported Runtime:** Python **3.11+** (verified on Python 3.12)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate --noinput
```

### Seed Demo Data
Supply disposable credentials via environment variables (never commit real passwords):

```bash
export EVAL_ADMIN_USERNAME=demo_admin
export EVAL_ADMIN_PASSWORD="<disposable-password>"
export EVAL_AUDITOR_USERNAME=demo_auditor
export EVAL_AUDITOR_PASSWORD="<disposable-password>"
export EVAL_TECHNICIAN_USERNAME=demo_technician
export EVAL_TECHNICIAN_PASSWORD="<disposable-password>"

python manage.py seed_demo
```

### Start Server & Run Tests

```bash
python manage.py runserver 127.0.0.1:8000 --noreload
python manage.py test
```

* **Django `APITestCase` Suite:** **5/5 passed** (health check, idempotent `seed_demo`, load/unload + `A1` guard + `MovementLog`, RBAC `403` enforcement, admin user CRUD + self-delete guard).

---

## 🔌 Key Endpoints

| Method & Path | Role | Purpose |
| --- | --- | --- |
| `GET /health/` | Public | Unauthenticated `200 OK` readiness check |
| `POST /api/auth/login/` | Public | JWT login (`access`, `refresh`, `user`) |
| `GET /api/auth/me/` | Any Auth | Current user profile |
| `GET /api/warehouse/map/` | Any Auth | 25 grid cells (`A1`–`E5`) + summary counts |
| `POST /api/warehouse/load/` | Tech, Admin | Validate & load pallet from `A1` into storage |
| `POST /api/warehouse/unload/` | Tech, Admin | Unload pallet via `A1` & remove from stock |
| `GET /api/shuttle/` | Any Auth | DB-backed shuttle ID, status & battery % |
| `GET /api/auditor/dashboard/` | Auditor, Admin | Counts, 7-day history, active pallets & `MovementLog` |
| `GET/POST /api/users/` | Admin | List / create user accounts |
| `PATCH/DELETE /api/users/<id>/` | Admin | Update role / remove user (with self-lockout guard) |
| `POST /api/users/<id>/reset-password/` | Admin | Reset a user's password |

---

## ⚙️ Environment Variables
See [.env.example](./.env.example):
* `SQLITE_PATH`: SQLite DB path for local evaluation.
* `DATABASE_URL`: PostgreSQL connection URL for hosted deployment (overrides `SQLITE_PATH`).
* `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`
* `EVAL_ADMIN_*`, `EVAL_AUDITOR_*`, `EVAL_TECHNICIAN_*`
