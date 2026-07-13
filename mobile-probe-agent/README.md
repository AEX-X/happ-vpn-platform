# Mobile Probe Agent (Termux)

> Part of **[HAPP VPN](../README.md)** — service ⑤.

An Android-side agent for Termux. It receives a JSON-profile URL from
[`mobile-bridge`](../mobile-bridge/README.md), starts Xray locally, and verifies that
traffic actually leaves through the phone's **mobile** network.

## What it checks

- The phone downloads the JSON profile itself.
- Xray is started on the phone.
- Traffic is checked through the local SOCKS proxy `127.0.0.1:10808`.
- `https://api.ipify.org` must return the tested server's IP.

## Install (in Termux)

```bash
pkg update
pkg install python curl
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn agent:app --host 127.0.0.1 --port 8765
```

Put `xray` on `PATH`, or set `XRAY_BIN` in `.env`.

## Verify

On the phone (Termux), the agent's own health endpoint is on port **8765**:

```bash
curl http://127.0.0.1:8765/health
```

From the PC, reach it through the bridge's `adb forward` (the bridge maps the agent
port for you); the bridge's own health is on `18764`.
