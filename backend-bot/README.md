# Probe Bot

> Part of **[HAPP VPN](../README.md)** — service ③ (the core).

A Telegram bot + worker that provisions and stress-tests candidate servers as
mobile-entry VPN endpoints.

## What it does

- Stores server profiles with SSH access (secrets encrypted at rest with Fernet).
- Queues one server, several servers, or a whole group.
- On each target, deploys a temporary **Xray + HAProxy + nftables + nginx** (Reality)
  stack and verifies every component and the tunnel end-to-end.
- Generates four raw client profiles per run:
  `mobile-vk.compat.json`, `mobile-vk.pure.json`, `mobile-max.compat.json`,
  `mobile-max.pure.json`.
- Publishes them through an HTTPS distributor (Hiddify static) on a separate host.
- Records a verdict and updates a per-IP-prefix reputation.
- Lets an operator mark the mobile-check result from Telegram.

## Run

```bash
cp .env.example .env      # fill BOT_TOKEN, BOT_SECRET_KEY, ADMIN_CHAT_IDS, distributor SSH
docker compose up --build bot bot_worker    # from the repo root
```

Two services:

- `bot` — Telegram bot (long polling).
- `bot_worker` — queue executor + internal API on `127.0.0.1:8001` (host side; the
  container binds `:8080` and compose maps it to loopback only).

## Important

- The worker treats target servers as **disposable probe hosts** and overwrites
  `xray`, `haproxy`, `nginx`, `nftables` and sysctl configs on them. Use `root` or a
  user with passwordless `sudo`.
- The mobile verdict is a real success only if at least one of the `vk` / `max`
  channels actually worked.

## Android auto-test (roadmap)

`MOBILE_AUTOTEST_ENABLED=false` by default (no SIM hardware yet). The pipeline is
already built for the automated stage:

- with `MOBILE_AUTOTEST_ENABLED=true`, the worker queues published checks for Android;
- the Docker worker reaches a Windows-host `mobile-bridge` via `MOBILE_BRIDGE_URL`;
- the bridge drives the phone over ADB and forwards jobs to the Termux agent;
- the agent runs Xray with the JSON profile and verifies egress via `api.ipify.org`.

Operator commands: `/probe_status`, `/retry_mobile <run_key>`,
`/manual_override <run_key> <ok|fail>`.

Bridge and agent code live alongside this service:
[`mobile-bridge/`](../mobile-bridge/README.md) · [`mobile-probe-agent/`](../mobile-probe-agent/README.md).
