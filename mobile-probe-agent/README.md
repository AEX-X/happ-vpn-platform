# Mobile Probe Agent

Android-side agent for Termux. It receives a JSON profile URL from `mobile-bridge`, starts Xray locally, and verifies traffic through the phone's mobile network.

## Что проверяется

- JSON скачивается самим телефоном.
- Xray запускается на телефоне.
- Проверка идёт через локальный SOCKS `127.0.0.1:10808`.
- `https://api.ipify.org` должен вернуть IP тестируемого сервера.

## Установка в Termux

```bash
pkg update
pkg install python curl
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn agent:app --host 127.0.0.1 --port 8765
```

Нужно отдельно положить `xray` в `PATH` или прописать путь в `XRAY_BIN` внутри `.env`.

## Проверка с ПК

После запуска `mobile-bridge`:

```powershell
Invoke-WebRequest http://127.0.0.1:18764/health
```
