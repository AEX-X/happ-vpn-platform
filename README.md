<p align="right"><b>🇬🇧 English</b> · <a href="README.ru.md">🇷🇺 Русский</a></p>

<p align="center">
  <img src="https://raw.githubusercontent.com/AEX-302/happ-vpn-platform/main/assets/banner.png" alt="HAPP VPN — Distributed VPN Platform" width="100%"/>
</p>

<h1 align="center">HAPP VPN — Distributed VPN Platform</h1>

<p align="center">
  <b>A censorship-resistant VPN platform built as five cooperating services:</b><br/>
  a Telegram-WebApp client, a JWT API, and an autonomous bot that SSH-orchestrates,
  deploys and stress-tests VPN servers — down to a phone on a real mobile network.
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
  <a href="https://aex-302.github.io/happ-vpn-platform/#servers"><b>🌐 Live demo — 3D-globe WebApp</b></a>
</p>

---

## 📌 What this is

**HAPP VPN** is not a single app — it's a small **distributed system** that automates
the whole lifecycle of running a censorship-resistant VPN:

1. A user opens a **Telegram WebApp** (3D-globe UI) and gets connected.
2. A **FastAPI backend** authenticates them via Telegram `initData` and issues a JWT.
3. Behind the scenes, an **autonomous probe bot** keeps the server fleet healthy: it
   SSHes into candidate servers, deploys a full **Xray + HAProxy + nftables + nginx**
   Reality stack, generates client profiles, publishes them, and **proves each tunnel
   actually works** — including a hardware-in-the-loop test through a real Android
   phone on a mobile carrier network.

The hard part isn't the UI — it's the **automation and protocol engineering** that
keeps working exit nodes available under active censorship.

## 🏗 Architecture

```mermaid
flowchart TB
    subgraph client["① Client"]
        FE["Telegram WebApp<br/>(Vite · 3D globe)"]
    end
    subgraph api["② API"]
        BE["FastAPI<br/>JWT · Telegram initData"]
        DB[("PostgreSQL")]
    end
    subgraph control["③ Probe control plane"]
        BOT["Telegram Bot<br/>(aiogram)"]
        WORK["Async Worker<br/>queue · scheduler · verdicts"]
        BDB[("SQLite queue")]
    end
    subgraph fleet["④ Server fleet (targets)"]
        SRV["Xray + HAProxy<br/>nftables + nginx<br/>(VLESS · Reality)"]
    end
    subgraph mobile["⑤ Hardware-in-the-loop"]
        BR["Mobile Bridge<br/>(Windows · ADB)"]
        AG["Termux Agent<br/>(Android · Xray)"]
    end

    FE <-->|"/api"| BE
    BE <--> DB
    BOT <--> BDB
    WORK <--> BDB
    WORK -->|"asyncssh: deploy + verify"| SRV
    WORK -->|"publish profiles"| DIST["HTTPS distributor"]
    WORK -->|"mobile test"| BR
    BR -->|"ADB"| AG
    AG -->|"real mobile egress"| SRV
```

## 🧩 The five services

| # | Service | Path | Stack | Role |
|---|---|---|---|---|
| ① | **Frontend** | [`src/`](src/) | Vite · vanilla JS · three.js/globe.gl | Telegram-WebApp VPN client with a 3D globe, server list, referrals |
| ② | **Backend API** | [`backend/`](backend/) | FastAPI · async SQLAlchemy · JWT | Telegram `initData` auth, `/api/me`, SQLite/Postgres |
| ③ | **Probe Bot** | [`backend-bot/`](backend-bot/) | aiogram · asyncssh · APScheduler | The core: SSH-deploys VPN stacks, tests protocols, records verdicts |
| ④ | **Mobile Bridge** | [`mobile-bridge/`](mobile-bridge/) | FastAPI · ADB | Drives a physical Android phone from the host |
| ⑤ | **Mobile Probe Agent** | [`mobile-probe-agent/`](mobile-probe-agent/) | FastAPI · Xray | On-phone agent that verifies egress over the mobile network |

Deep dive: **[ARCHITECTURE.md](ARCHITECTURE.md)** · protocol research: **[server-artifacts/](server-artifacts/README.md)**

## 🔬 The probe pipeline (what makes it interesting)

```mermaid
flowchart LR
    Q["queued"] --> SSH["SSH deploy<br/>Xray+HAProxy+<br/>nftables+nginx"]
    SSH --> V["verify stack<br/>haproxy -c · xray -test<br/>nginx -t · tunnel check"]
    V --> P["publish 4 profiles<br/>vk/max · compat/pure"]
    P --> M["mobile verdict<br/>(phone on carrier)"]
    M --> R["record verdict<br/>+ per-prefix reputation"]
    V -. failure .-> C["auto-cleanup<br/>the server"]
```

Every candidate server is treated as **disposable**: the worker installs the stack,
validates every component, tunnels through a local SOCKS proxy to confirm real
egress, generates **VLESS + Reality (XTLS-Vision)** profiles with SNI camouflage,
publishes them via an SSH distributor, and finally proves the profile on a **real
phone over mobile data**. Results feed a **per-IP-prefix reputation** system so
flaky exit ranges are down-weighted over time.

## 🛠 Tech highlights

- **Infrastructure automation** — `asyncssh` orchestration with retry/backoff,
  injection-safe remote commands (`shlex.quote` throughout), remote verify scripts.
- **Protocol engineering** — VLESS + Reality/XTLS-Vision, Hysteria2, TUIC v5, QUIC;
  X25519 keypair generation; dual SNI-camouflage channels.
- **Correct Telegram auth** — `initData` HMAC validated with the `WebAppData` key
  derivation and constant-time comparison.
- **Production-minded async** — concurrency-limited job queue, APScheduler TTL reaper,
  graceful shutdown, `selectinload` to avoid N+1.
- **No-framework frontend** — a clean reactive store (`store/actions/events/bindings`)
  driving a globe.gl + three.js 3D globe.

## 🚀 Quick start

```bash
# 1. Probe bot + Postgres (Docker)
cp backend-bot/.env.example backend-bot/.env   # fill in your own values
docker compose up --build bot bot_worker

# 2. Backend API (local)
cd backend && cp .env.example .env
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8001

# 3. Frontend (Telegram WebApp)
npm install
npm run dev            # or: npm run build
```

Each service has its own README with details:
[backend](backend/README.md) · [backend-bot](backend-bot/README.md) ·
[mobile-bridge](mobile-bridge/README.md) · [mobile-probe-agent](mobile-probe-agent/README.md)

## 🗺 Status & roadmap

This is a working **MVP** of a real platform, with a few scoped shortcuts (called out
honestly rather than hidden):

- ✅ WebApp, auth, probe deploy/verify, profile generation, distributor publishing, verdicts.
- 🟡 **Mobile verdict** — the ADB bridge + Termux agent are built; the final pass/fail is
  currently a manual `/manual_override` while automated hardware-in-the-loop testing
  (`MOBILE_AUTOTEST_ENABLED`) waits on dedicated SIM hardware. Design is complete.
- 🟡 **Backend `/api/me`** — contract-first stub, ready to swap for live data (Marzban)
  without changing the API contract.

## 🔒 Security & secrets

This repository is **sanitized**. Real server IPs, domains, VPN credentials, tokens and
SSH secrets were removed; `.env.example` files carry placeholders only, and
[`server-artifacts/`](server-artifacts/README.md) keeps the protocol research as
sanitized examples. Never commit a real `.env`.

## 📄 License

[MIT](LICENSE) · Русская версия README — [README.ru.md](README.ru.md)
