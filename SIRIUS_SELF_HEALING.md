# Sirius self-healing runbook

Дата: 2026-05-10

## Что было сломано

1. Reverse SSH tunnel с mini-PC на VPS не был поднят, поэтому:
   - `127.0.0.1:2222` на VPS не давал SSH к mini-PC;
   - `127.0.0.1:8080` на VPS не давал веб-доступ к Сириусу;
   - nginx показывал `502`.
2. `SiriusMonitor` запускал `start_monitor.bat`, а тот открывал консольный dashboard, не мониторинг.
3. Пароль Сириуса в `config.py` был устаревшим, авторизация давала `401`.
4. Proxy отдавал часть API-ответов без явного `Content-Length/Connection: close`, из-за чего браузер мог показывать «Соединение с панелью потеряно».
5. Сириус плохо переносит параллельные независимые веб-сессии. Браузер и монитор могли конфликтовать.
6. sirius-notify зависел от VPS — при проблемах с туннелем email не отправлялся.
7. Watchdog каждую минуту отправлял healthcheck, который уходил как пустое письмо.

## Что исправлено

### mini-PC: `C:\Users\User\.claude\Sirius_project`

- `SiriusMonitor` теперь запускает: `C:\Python314\python.exe sirius_monitor_v2.py`
- `SiriusProxy` теперь запускает: `C:\Python314\python.exe sirius_proxy.py`
- `SiriusTunnel` теперь запускает: `C:\Python314\python.exe ssh_tunnel.py`
- `SiriusNotify` теперь запускает: `C:\Python314\python.exe sirius_notify.py`
- Для всех четырёх задач выставлено: boot trigger, `StartWhenAvailable=True`, `RestartCount=999`, `RestartInterval=1 minute`, без лимита времени выполнения, `MultipleInstances=IgnoreNew`.
- Добавлен `SiriusWatchdog` (watchdog_v5.2.ps1): проверяет все компоненты каждые 60 сек, с экспоненциальным бэкоффом при сбоях. Сам перезапускается каждые 24ч.
- Добавлен статус-скрипт `sirius_status.ps1`.

### proxy/session sharing

`SiriusProxy` добавляет `Content-Length` и `Connection: close` для proxied responses,
выставляет браузеру cookie `session=<session.txt>`. Монитор владеет единственной
живой сессией Сириуса, браузер пользуется этой же сессией через proxy.

### Email перенесён на mini-PC

`sirius_notify.py` работает локально на мини-ПК и отправляет email напрямую
через Mail.ru SMTP (smtp.mail.ru:465). VPS в цепочке email не участвует.

**Текущая конфигурация email:**
- Отправитель: `a_sirius@internet.ru`
- Получатель: `a_sirius@internet.ru` (самому себе)
- SMTP: `smtp.mail.ru:465` (SSL)
- Триггер: только Пожар (state_class 1)

### Watchdog healthcheck

Healthcheck-запросы от watchdog (`{"text":"healthcheck"}`) игнорируются
notify-сервером — не отправляются как email.

### VPS

- nginx basic-auth для внешнего доступа (URL: `http://193.242.109.68/`, user: `admin`)
- nginx proxy → `http://127.0.0.1:8080`
- sirius-notify и healthcheck удалены (больше не нужны)

## Проверка

### mini-PC

```powershell
Get-ScheduledTask SiriusMonitor,SiriusProxy,SiriusTunnel,SiriusNotify,SiriusWatchdog | Select TaskName,State
Get-Content C:\Users\User\.claude\Sirius_project\watchdog.log -Tail 50
Get-Content C:\Users\User\.claude\Sirius_project\state.json
```

Код `LastTaskResult = 267009` для running task нормален (Windows Scheduler: task is currently running).

## Рабочий пользовательский сценарий

1. Открыть `http://193.242.109.68/`.
2. Ввести внешний nginx basic-auth.
3. Сириус должен открыться без отдельного внутреннего логина, используя session monitor/proxy.

## Осторожно

- Не делать `Stop-Process -Name python -Force`: это убьёт tunnel/proxy/monitor/notify/watchdog сразу.
- Если надо перезапустить компонент — использовать `Stop-ScheduledTask` / `Start-ScheduledTask` по конкретной задаче.
- Не хранить секреты в runbook/memory.
