# Backend API

> Part of **[HAPP VPN](../README.md)** — service ②.

A minimal FastAPI backend: verifies Telegram WebApp `initData`, issues a JWT, and
serves `GET /api/me`. Storage is async SQLAlchemy over SQLite or PostgreSQL. The
`/api/me` payload is contract-first (a JSON stub) so it can later be backed by real
data (e.g. Marzban) without changing the API contract.

## Run (SQLite, no Docker)

```bash
cd backend
cp .env.example .env          # then set a real JWT_SECRET, or HAPP_DEV_MODE=true for dev
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Port **8001** avoids the commonly reserved 8000 on Windows; the root `vite.config.js`
proxy targets 8001. If port 8000 gives `WinError 10013`, that port is reserved/blocked —
use another one and adjust the Vite proxy target.

## Run (PostgreSQL via Docker)

```bash
docker compose up -d postgres        # from repo root; host port 5433 to avoid :5432 clashes
# backend/.env:
# DATABASE_URL=postgresql+asyncpg://happ:happ@127.0.0.1:5433/happ
python scripts/check_pg.py           # connectivity check
```

`database.py` sets `pool_pre_ping`, timeouts and `ssl=False` for the local container;
`main.py` retries `create_all` a few times while the DB comes up.

## Endpoints

- `POST /api/auth/telegram` — body `{ "init_data": "..." }`. With `HAPP_DEV_MODE=true`
  and an empty `init_data`, the dev frontend sends `{ "telegram_id": 1000000001 }`.
- `GET /api/me` — header `Authorization: Bearer <token>`. snake_case payload shaped like
  `app/data/me_stub.json` (the `ref_link` field is personalised per user).

## Security notes

- `initData` HMAC is verified with the `WebAppData` key derivation and a constant-time
  compare, plus an `auth_date` freshness check (replay protection).
- The app **refuses to boot** with a placeholder/short `JWT_SECRET` unless `HAPP_DEV_MODE`
  is on.
- `HAPP_DEV_MODE` bypasses signature checks and must be **false** in production.
- Set an explicit `CORS_ORIGINS` allow-list in production (not `*`).
