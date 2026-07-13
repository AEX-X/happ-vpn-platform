# Mobile Bridge

Windows-side bridge between Docker `bot_worker` and Android Termux agent.

## Назначение

`bot_worker` не должен напрямую управлять USB/ADB из Docker. Этот bridge запускается на Windows-хосте, видит телефон через `adb`, делает `adb forward` и проксирует задания в Android-agent.

## Запуск

```powershell
cd mobile-bridge
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app:app --host 127.0.0.1 --port 18764
```

Перед запуском:

- установи Android Platform Tools;
- включи USB debugging на Android;
- подключи телефон по USB;
- подтверди RSA fingerprint;
- проверь `adb devices`.

Проверка:

```powershell
Invoke-WebRequest http://127.0.0.1:18764/health
```
