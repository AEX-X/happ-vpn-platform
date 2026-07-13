# Architecture

HAPP VPN is a small **distributed system** whose job is to keep a fleet of
censorship-resistant VPN exit nodes healthy and reachable — automatically. This
document explains how the pieces fit together and, more importantly, **why** the
design looks the way it does.

## System overview

```mermaid
flowchart TB
    U["👤 User"] -->|Telegram WebApp| FE["Frontend<br/>Vite · 3D globe"]
    FE -->|"POST /api/auth/telegram<br/>GET /api/me"| BE["Backend API<br/>FastAPI · JWT"]
    BE --> PG[("PostgreSQL")]

    A["🛠 Operator"] -->|commands| BOT["Probe Bot<br/>aiogram"]
    BOT --> Q[("SQLite queue")]
    WORK["Worker<br/>scheduler · verdicts"] --> Q
    WORK -->|"asyncssh"| FLEET["Target servers<br/>Xray+HAProxy+nftables+nginx"]
    WORK -->|"publish"| DIST["HTTPS distributor<br/>(Hiddify static)"]
    WORK -->|"HTTP"| BRIDGE["Mobile Bridge<br/>Windows · ADB"]
    BRIDGE -->|"ADB"| AGENT["Termux Agent<br/>Android · Xray"]
    AGENT -->|"real mobile egress"| FLEET
    FE -.->|"downloads profile"| DIST
```

The two halves are decoupled: the **user-facing plane** (frontend + backend) serves
clients, while the **control plane** (bot + worker) keeps the exit-node fleet alive.
They meet only at the published profiles — the control plane produces them, the client
consumes them.

## Components

| Component | Language / stack | Responsibility |
|---|---|---|
| **Frontend** | Vite, vanilla JS, three.js/globe.gl | Telegram-WebApp UI: connect, browse servers, referrals |
| **Backend API** | FastAPI, async SQLAlchemy, PyJWT | Verify Telegram `initData`, issue JWT, serve `/api/me` |
| **Probe Bot** | aiogram (long polling) | Operator control plane: register servers, queue probes |
| **Worker** | asyncio, asyncssh, APScheduler | Deploy stacks, verify tunnels, publish profiles, score verdicts |
| **Mobile Bridge** | FastAPI, ADB | Drive a physical Android phone from the host |
| **Termux Agent** | FastAPI, Xray | Run a profile on the phone, verify egress over mobile data |

## The probe lifecycle

The heart of the system. Each candidate server is treated as a **disposable probe host** —
the worker fully provisions it, proves it works, then can tear it back down.

```mermaid
sequenceDiagram
    participant Op as Operator
    participant Bot as Probe Bot
    participant W as Worker
    participant S as Target server
    participant D as Distributor
    participant Ph as Phone (agent)

    Op->>Bot: /probe <server>
    Bot->>W: enqueue run (status=queued)
    W->>S: asyncssh connect (+ retry/backoff)
    W->>S: install Xray+HAProxy+nftables+nginx (Reality)
    W->>S: verify (haproxy -c · xray -test · nginx -t)
    W->>S: tunnel through local SOCKS → confirm egress IP
    W->>D: publish 4 profiles (vk/max · compat/pure)
    W->>Ph: mobile test (optional, over carrier)
    Ph->>S: connect via mobile data, check exit IP
    Ph-->>W: pass / fail
    W->>W: record verdict + per-prefix reputation
    Note over W,S: on any failure → auto-cleanup the server
```

## Key design decisions

### 1. Disposable, fully-automated probe hosts
Servers are provisioned from scratch every run rather than kept as pets. The worker
installs the whole stack, **validates every component** (`haproxy -c`, `xray -test`,
`nginx -t`), and only trusts a server once traffic actually tunnels through it. This
makes results reproducible and lets the fleet scale horizontally.

### 2. VLESS + Reality with SNI camouflage
Reality (XTLS-Vision) makes the TLS handshake indistinguishable from real traffic to a
borrowed SNI (`vk.com`, `max.ru`) — domains a carrier won't block. Two channels are
generated per server so a phone can be tested against both.

### 3. Mobile-entry, verified on real hardware
Censorship shows up differently on mobile carriers than on datacenter links, so the
final proof runs on an **actual phone over mobile data** (ADB bridge → Termux agent →
Xray → check exit IP). This hardware-in-the-loop step is the difference between "the
config is valid" and "it actually works where users are."

### 4. Per-IP-prefix reputation
Verdicts don't just pass/fail a single run — they update a **reputation score per IP
prefix**, so exit ranges that repeatedly fail are down-weighted over time. This turns
one-off tests into a feedback loop.

### 5. Injection-safe remote execution
Every remote command is wrapped in `bash -lc {shlex.quote(...)}` and every interpolated
path/argument is individually quoted; run keys are server-generated
(`secrets.token_hex`). Operator input never reaches a remote shell unquoted.

### 6. Encrypted secrets at rest
Per-server SSH credentials are stored encrypted with **Fernet** (authenticated
AES-128-CBC + HMAC), keyed by a deterministic derivation so they survive restarts.

### 7. Pragmatic MVP boundaries (called out honestly)
- **SQLite as the queue** for MVP simplicity (Postgres is already wired in compose for
  the scale-up path).
- **Manual mobile verdict** (`/manual_override`) until dedicated SIM hardware is
  available; the automated path (`MOBILE_AUTOTEST_ENABLED`) is built and waiting.
- **Backend `/api/me` is contract-first** — a stable JSON contract backed by a stub,
  ready to swap for live data (Marzban) without changing the API.

## Security model

- **Auth boundary** — Telegram `initData` HMAC is verified with the correct `WebAppData`
  key derivation and a constant-time compare; JWTs pin `HS256`.
- **Least privilege** — the internal worker API binds loopback; the bot's admin filter
  fails **closed** (no admins configured → nobody is admin).
- **No secrets in the repo** — real hosts, tokens, VPN credentials and SSH secrets live
  only in a git-ignored `.env`; everything committed uses placeholders.

## Scaling & roadmap

- Move the queue from SQLite to Postgres (already in compose) with an atomic
  `UPDATE ... WHERE status='queued'` claim for multiple workers.
- Redis-backed FSM for the WebApp/bot state.
- Automated hardware-in-the-loop mobile testing once SIM hardware is provisioned.
- Replace the `/api/me` stub with live Marzban-backed data behind the same contract.
