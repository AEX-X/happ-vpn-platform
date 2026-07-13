# Mobile Bridge

> Part of **[HAPP VPN](../README.md)** — service ④.

A Windows-host bridge between the Docker `bot_worker` and the Android Termux agent.

The worker must not drive USB/ADB from inside Docker, so this bridge runs on the
Windows host, sees the phone over `adb`, sets up `adb forward`, and proxies jobs to
the on-phone agent.

## Run

```powershell
cd mobile-bridge
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app:app --host 127.0.0.1 --port 18764
```

Bind to `127.0.0.1` (loopback); only expose it deliberately. Before running:

- install Android Platform Tools;
- enable USB debugging on the phone and connect it over USB;
- accept the RSA fingerprint prompt;
- confirm `adb devices` lists the phone as `device`.

## Verify

```powershell
Invoke-WebRequest http://127.0.0.1:18764/health
```
