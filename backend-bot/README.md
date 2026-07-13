# Probe Bot

Локальный Telegram-бот для параллельной проверки серверов как mobile-entry кандидатов.

## Что умеет

- Хранит профили серверов с SSH-доступом
- Ставит в очередь один сервер, несколько серверов или целую группу
- Поднимает на каждом целевом сервере временный стек `Xray + HAProxy + nftables + nginx`
- Генерирует четыре raw JSON-профиля на каждый запуск:
  - `mobile-vk.compat.json`
  - `mobile-vk.pure.json`
  - `mobile-max.compat.json`
  - `mobile-max.pure.json`
- Публикует эти файлы через HTTPS-distributor (Hiddify) на отдельном сервере
- Позволяет вручную отметить результат мобильной проверки через Telegram

## Запуск

1. Скопируй `.env.example` → `.env` и открой его
2. Заполни:
   - `BOT_TOKEN`
   - `BOT_SECRET_KEY`
   - `ADMIN_CHAT_IDS`
   - SSH-доступ к венскому distributor-серверу
   - `DISTRIBUTOR_STATIC_URL_PREFIX`, если secret/static path в Hiddify изменится
3. Запусти Docker Desktop
4. Выполни:

```bash
docker compose up --build bot bot_worker
```

## Сервисы

- `bot`: Telegram-бот на long polling
- `bot_worker`: исполнитель очереди и внутренний API на `127.0.0.1:8001`

## Важно

- Worker считает целевые серверы одноразовыми probe-хостами и перезаписывает на них `xray`, `haproxy`, `nginx`, `nftables` и sysctl-конфиги.
- Используй `root` или пользователя с passwordless `sudo`.
- Мобильный verdict остаётся ручным: запуск становится успешным, если хотя бы один из каналов `vk` или `max` реально заработал.

## Android-автопроверка

В текущей конфигурации `MOBILE_AUTOTEST_ENABLED=false`, потому что телефона с SIM пока нет. Бот уже готов к будущему Android-этапу:

- после включения `MOBILE_AUTOTEST_ENABLED=true` worker будет автоматически ставить опубликованные проверки в Android-очередь;
- Docker worker будет обращаться к `mobile-bridge` на Windows-хосте через `MOBILE_BRIDGE_URL`;
- `mobile-bridge` будет управлять телефоном через ADB и передавать задания в Termux-agent;
- Termux-agent будет запускать Xray с JSON-профилем и проверять выход через `api.ipify.org`.

Команды:

- `/probe_status` — состояние автопроверки, bridge и Android-очереди;
- `/retry_mobile <run_key>` — повторить мобильный этап для уже опубликованного запуска;
- `/manual_override <run_key> <ok|fail>` — ручной итог, если Android временно недоступен.

Код bridge и agent лежит рядом с bot-service:

- `mobile-bridge/`
- `mobile-probe-agent/`
