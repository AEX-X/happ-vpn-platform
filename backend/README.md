# HAPP VPN API (фаза 2, без Marzban)

Минимальный бекенд: SQLite или PostgreSQL, JWT, проверка Telegram `initData`, ответ `GET /api/me` из JSON-заглушки.

## Быстрый старт (SQLite, без Docker)

1. Скопируй окружение: `cd backend` → `copy .env.example .env` (по умолчанию `sqlite+aiosqlite:///./happ_local.db`).
2. `pip install -r requirements.txt`
3. `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8001`  
   (Порт **8001** — чтобы не пересекаться с занятым или зарезервированным **8000** на Windows; прокси Vite настроен на 8001.)

В `.env`: `JWT_SECRET`, для фронта без Telegram — `HAPP_DEV_MODE=true`, `BOT_TOKEN` пустой.

### Ошибка `WinError 10013` на порту 8000

Значит система не даёт слушать этот порт (занят, исключённый диапазон Windows/Hyper-V, политика). Используй другой порт, например **8001** (как выше), и при необходимости поправь `target` в корневом `vite.config.js`.

## Postgres (Docker)

Из корня репозитория: `docker compose up -d postgres`. Контейнер слушает **порт 5433** на хосте (чтобы не пересечься с уже установленным Postgres на `:5432`). В `backend/.env`: `DATABASE_URL=postgresql+asyncpg://happ:happ@127.0.0.1:5433/happ`.

Проверка: `python scripts/test_pg.py` из папки `backend`.

В `database.py` для Postgres заданы `pool_pre_ping`, таймауты и `ssl=False` для локального Docker. В `main.py` при старте несколько повторов `create_all`, если БД ещё поднимается.

## Эндпоинты

- `POST /api/auth/telegram` — тело `{ "init_data": "..." }` или при `HAPP_DEV_MODE=true` и пустом `init_data` на фронте в dev уходит `{ "telegram_id": 1000000001 }`.
- `GET /api/me` — заголовок `Authorization: Bearer <token>`. Ответ в формате snake_case, как в `app/data/me_stub.json` (поле `ref_link` подставляется под пользователя).

## CORS

`CORS_ORIGINS=*` для локалки. В проде укажи домен WebApp через запятую.

## Дальше (Marzban)

Заменить сборку тела `GET /api/me` в `stub_payload.py` на данные из БД и вызовы Marzban, не меняя контракт без необходимости.
