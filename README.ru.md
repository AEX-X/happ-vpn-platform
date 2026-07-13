<p align="right"><a href="README.md">🇬🇧 English</a> · <b>🇷🇺 Русский</b></p>

<p align="center">
  <img src="https://raw.githubusercontent.com/AEX-302/happ-vpn-platform/main/assets/banner.png" alt="HAPP VPN — распределённая VPN-платформа" width="100%"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/aiogram-3-2CA5E0?logo=telegram&logoColor=white" alt="aiogram"/>
  <img src="https://img.shields.io/badge/asyncssh-orchestration-1BA39C" alt="asyncssh"/>
  <img src="https://img.shields.io/badge/Vite-WebApp-646CFF?logo=vite&logoColor=white" alt="Vite"/>
  <img src="https://img.shields.io/badge/Xray%2FReality-XTLS-8B5CF6" alt="Xray Reality"/>
  <img src="https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white" alt="Docker"/>
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT"/>
</p>

<p align="center">
  <a href="https://github.com/AEX-302/happ-vpn-platform/actions/workflows/ci.yml"><img src="https://github.com/AEX-302/happ-vpn-platform/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
  &nbsp;·&nbsp;
  <a href="https://aex-302.github.io/happ-vpn-platform/#servers"><b>🌐 Живое демо — 3D-глобус WebApp</b></a>
</p>

<h1 align="center">HAPP VPN — распределённая VPN-платформа</h1>

<p align="center">
  <b>Устойчивый к цензуре VPN как пять взаимодействующих сервисов:</b><br/>
  Telegram-WebApp клиент, JWT-API и автономный бот, который по SSH разворачивает,
  публикует и стресс-тестирует VPN-серверы — вплоть до реального телефона в мобильной сети.
</p>

---

## 📌 Что это

**HAPP VPN** — это не одно приложение, а небольшая **распределённая система**, которая
автоматизирует весь жизненный цикл устойчивого к цензуре VPN:

1. Пользователь открывает **Telegram WebApp** (UI с 3D-глобусом) и подключается.
2. **FastAPI-бэкенд** авторизует его через Telegram `initData` и выдаёт JWT.
3. За кулисами **автономный probe-бот** держит парк серверов в рабочем состоянии: по
   SSH разворачивает полный стек **Xray + HAProxy + nftables + nginx** (Reality),
   генерирует клиентские профили, публикует их и **доказывает, что тоннель реально
   работает** — в том числе через настоящий Android-телефон в мобильной сети.

Сложное здесь — не UI, а **автоматизация и работа с протоколами**, которые держат
рабочие выходные узлы доступными в условиях активной цензуры.

## 🏗 Архитектура

```mermaid
flowchart TB
    subgraph client["① Клиент"]
        FE["Telegram WebApp<br/>(Vite · 3D-глобус)"]
    end
    subgraph api["② API"]
        BE["FastAPI<br/>JWT · Telegram initData"]
        DB[("PostgreSQL")]
    end
    subgraph control["③ Управляющий слой"]
        BOT["Telegram-бот<br/>(aiogram)"]
        WORK["Async-воркер<br/>очередь · планировщик · вердикты"]
        BDB[("SQLite-очередь")]
    end
    subgraph fleet["④ Парк серверов"]
        SRV["Xray + HAProxy<br/>nftables + nginx<br/>(VLESS · Reality)"]
    end
    subgraph mobile["⑤ Проверка на железе"]
        BR["Mobile Bridge<br/>(Windows · ADB)"]
        AG["Termux-агент<br/>(Android · Xray)"]
    end

    FE <-->|"/api"| BE
    BE <--> DB
    BOT <--> BDB
    WORK <--> BDB
    WORK -->|"asyncssh: деплой + проверка"| SRV
    WORK -->|"публикация профилей"| DIST["HTTPS distributor"]
    WORK -->|"мобильный тест"| BR
    BR -->|"ADB"| AG
    AG -->|"реальный мобильный выход"| SRV
```

## 🧩 Пять сервисов

| # | Сервис | Путь | Стек | Роль |
|---|---|---|---|---|
| ① | **Frontend** | [`src/`](src/) | Vite · vanilla JS · three.js/globe.gl | Telegram-WebApp с 3D-глобусом, список серверов, рефералы |
| ② | **Backend API** | [`backend/`](backend/) | FastAPI · async SQLAlchemy · JWT | Авторизация Telegram `initData`, `/api/me`, SQLite/Postgres |
| ③ | **Probe Bot** | [`backend-bot/`](backend-bot/) | aiogram · asyncssh · APScheduler | Ядро: SSH-деплой стеков, тест протоколов, вердикты |
| ④ | **Mobile Bridge** | [`mobile-bridge/`](mobile-bridge/) | FastAPI · ADB | Управляет реальным Android-телефоном |
| ⑤ | **Termux Agent** | [`mobile-probe-agent/`](mobile-probe-agent/) | FastAPI · Xray | Проверяет выход через мобильную сеть |

Глубокий разбор: **[ARCHITECTURE.md](ARCHITECTURE.md)** · исследование протоколов: **[server-artifacts/](server-artifacts/README.md)**

## 🔬 Пайплайн probe

```mermaid
flowchart LR
    Q["в очереди"] --> SSH["SSH-деплой<br/>Xray+HAProxy+<br/>nftables+nginx"]
    SSH --> V["проверка стека<br/>haproxy -c · xray -test<br/>nginx -t · тоннель"]
    V --> P["публикация 4 профилей<br/>vk/max · compat/pure"]
    P --> M["мобильный вердикт<br/>(телефон в сети)"]
    M --> R["запись вердикта<br/>+ репутация префикса"]
    V -. сбой .-> C["авто-очистка<br/>сервера"]
```

Каждый сервер-кандидат считается **одноразовым**: воркер ставит стек, проверяет каждый
компонент, тоннелирует трафик через локальный SOCKS для подтверждения выхода, генерирует
профили **VLESS + Reality (XTLS-Vision)** с SNI-камуфляжем, публикует их через
SSH-distributor и наконец проверяет профиль на **реальном телефоне через мобильные
данные**. Результаты питают систему **репутации по IP-префиксам**.

## 🛠 Технические акценты

- **Инфраструктурная автоматизация** — оркестрация `asyncssh` с retry/backoff,
  защита от инъекций (`shlex.quote`), удалённые verify-скрипты.
- **Работа с протоколами** — VLESS + Reality/XTLS-Vision, Hysteria2, TUIC v5, QUIC;
  генерация X25519; два SNI-камуфляжных канала.
- **Корректная Telegram-авторизация** — `initData` HMAC с `WebAppData`-деривацией
  и сравнением за константное время.
- **Продуманный async** — очередь с лимитом конкурентности, APScheduler, graceful
  shutdown, `selectinload` против N+1.
- **Фронт без фреймворка** — чистый реактивный store + globe.gl/three.js глобус.

## 🚀 Быстрый старт

```bash
# 1. Probe-бот + Postgres (Docker)
cp backend-bot/.env.example backend-bot/.env   # заполни своими значениями
docker compose up --build bot bot_worker

# 2. Backend API (локально)
cd backend && cp .env.example .env
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001

# 3. Frontend (Telegram WebApp)
npm install
npm run dev
```

## 🗺 Статус и роадмап

Рабочий **MVP** реальной платформы с несколькими осознанными упрощениями (названы честно):

- ✅ WebApp, авторизация, деплой/проверка probe, генерация профилей, публикация, вердикты.
- 🟡 **Мобильный вердикт** — ADB-мост и Termux-агент готовы; финальный итог пока через
  ручной `/manual_override`, автоматический путь (`MOBILE_AUTOTEST_ENABLED`) ждёт SIM-железо.
- 🟡 **Backend `/api/me`** — contract-first заглушка, готова к замене на живые данные (Marzban).

## 🔒 Безопасность

Репозиторий **санитизирован**: реальные IP, домены, VPN-креды, токены и SSH-секреты
удалены; `.env.example` содержит только плейсхолдеры, а [`server-artifacts/`](server-artifacts/README.md)
хранит исследование протоколов в виде санитизированных примеров.

## 📄 Лицензия

[MIT](LICENSE)
