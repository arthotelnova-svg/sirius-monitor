# Sirius Changelog

## 2026-05-10

### Перенос почтового агента на mini-PC

- `sirius-notify.service` (Gmail SMTP relay) перенесён с VPS на mini-PC.
- На mini-PC создана задача `SiriusNotify`: `C:\Python314\python.exe sirius_notify.py`, слушает `127.0.0.1:8181`.
- `config.py`: `SMS_NOTIFY_URL` изменён с `http://193.242.109.68:8181/notify` на `http://127.0.0.1:8181/notify`.
- Watchdog обновлён до `v5.2` — мониторит и восстанавливает `SiriusNotify`.
- `sirius_status.ps1` обновлён — теперь отдаёт статус всех 5 задач включая `SiriusNotify`.
- На VPS: `sirius-notify.service` остановлен и disabled, UFW port 8181 закрыт, `/opt/sirius_notify.py` удалён.
- Проверено: notify endpoint отвечает OK, SMTP до Gmail с mini-PC работает, healthcheck зелёный.

## 2026-05-09

### Восстановление доступа

- Поднят reverse SSH tunnel mini-PC → VPS.
- Проверены listeners:
  - `127.0.0.1:2222` на VPS → SSH mini-PC;
  - `127.0.0.1:8080` на VPS → web proxy mini-PC.
- Внешний nginx начал отдавать dashboard вместо `502`.

### Исправление monitor

- Найдено: `SiriusMonitor` запускал `start_monitor.bat`, а не `sirius_monitor_v2.py`.
- Исправлено действие scheduled task.
- Обновлена авторизация Сириуса в `config.py`.
- Monitor успешно авторизуется, обновляет `state.json`, пишет `session.txt`.

### Исправление browser/proxy

- Исправлен proxy response framing:
  - добавлен `Content-Length`;
  - добавлен `Connection: close`.
- Добавлен session-sharing:
  - proxy выставляет cookie `session=<session.txt>`;
  - браузер использует session monitor’а;
  - уменьшается конфликт нескольких сессий Сириуса.

### Самовосстановление

- Нормализованы scheduled tasks:
  - `SiriusTunnel`;
  - `SiriusProxy`;
  - `SiriusMonitor`.
- Добавлена задача `SiriusWatchdog`.
- Уточнено после проверки 2026-05-10: active action `SiriusWatchdog` указывает на `watchdog_v5.ps1`; старый `sirius_watchdog.ps1` оставлен только как historical/backup файл.
- Добавлен VPS `sirius-healthcheck.timer`.
- Проверено: после ручной остановки `SiriusProxy` и `SiriusMonitor` watchdog поднял их обратно.
- Проверено браузером: интерфейс открывается как `Сириус - Сириус`, без login form и без `connection lost`.
