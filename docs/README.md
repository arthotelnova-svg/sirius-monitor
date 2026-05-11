# Sirius Remote Monitoring — документация передачи

Версия: 2026-05-10  
Система: удалённый доступ и мониторинг веб-интерфейса «Сириус» / Болид через mini-PC и VPS.

## Назначение

Система даёт:

1. Удалённый браузерный доступ к веб-интерфейсу Сириуса через VPS.
2. Фоновый мониторинг событий Сириуса на mini-PC.
3. Уведомления при тревожных событиях — локальный notify server на mini-PC (Gmail SMTP).
4. Самовосстановление после перезагрузки mini-PC, падения Python-процессов или обрыва туннеля.

## Быстрый доступ

Внешний URL:

```text
http://193.242.109.68/
```

Доступ закрыт nginx Basic Auth. Логины/пароли передаются отдельно, **не хранятся в этой документации**.

## Архитектура

```text
[Сириус / Болид]
  IP: 192.168.127.254:80
        ▲
        │ Ethernet
        ▼
[mini-PC Windows]
  192.168.127.100 на интерфейсе к Сириусу
  Python scripts:
    - ssh_tunnel.py
    - sirius_proxy.py
    - sirius_monitor_v2.py
    - watchdog_v5.ps1
        ▲
        │ reverse SSH tunnel
        │ VPS:2222 -> mini-PC:22
        │ VPS:8080 -> mini-PC:8080
        ▼
[VPS Ubuntu 193.242.109.68]
  nginx :80 + Basic Auth
      -> http://127.0.0.1:8080
  sirius-healthcheck.timer
        ▲
        │ Browser
        ▼
[Пользователь / IT / сервисная организация]
```

## Компоненты

### 1. Сириус

- IP: `192.168.127.254`
- Веб: `http://192.168.127.254/`
- API неофициальный, реверс-инжиниринг веб-клиента.
- Важная особенность: Сириус плохо переносит несколько независимых веб-сессий. Поэтому proxy использует session-sharing: браузер получает cookie с сессией, которую держит monitor.

### 2. mini-PC Windows

Рабочий каталог:

```text
C:\Users\User\.claude\Sirius_project
```

Основные файлы:

| Файл | Назначение |
|---|---|
| `config.py` | Конфигурация Сириуса, notify, интервал polling |
| `ssh_tunnel.py` | Reverse SSH tunnel на VPS |
| `sirius_proxy.py` | HTTP proxy для веб-доступа к Сириусу |
| `sirius_monitor_v2.py` | Polling событий Сириуса и уведомления |
| `sirius_notify.py` | Локальный notify server :8181 (Gmail SMTP) |
| `watchdog_v5.2.ps1` | **Активный** watchdog v5.2: следит за sshd/tunnel/proxy/monitor/notify/session |
| `sirius_watchdog.ps1`, `sirius_watchdog_v*.ps1` | Старые версии/backup watchdog, не active action |
| `sirius_status.ps1` | Статус для VPS healthcheck |
| `state.json` | Текущее состояние monitor для dashboard/watchdog |
| `session.txt` | Текущая session Сириуса, которой пользуются monitor и proxy |
| `watchdog_state.json` | Persistent state watchdog v5: tier, counters, backoff |
| `watchdog.lock` | Heartbeat/lock watchdog, защита от дублей |
| `watchdog.log` | Лог watchdog |
| `monitor.log` | Лог monitor |
| `proxy_debug.log` | Лог HTTP-запросов proxy |
| `tunnel.log` | Лог reverse tunnel |

Планировщик Windows:

| Task | Action | Назначение |
|---|---|---|
| `SiriusTunnel` | `C:\Python314\python.exe ssh_tunnel.py` | Reverse tunnel `2222/8080` |
| `SiriusProxy` | `C:\Python314\python.exe sirius_proxy.py` | Локальный proxy `127.0.0.1:8080` |
| `SiriusMonitor` | `C:\Python314\python.exe sirius_monitor_v2.py` | Мониторинг событий |
| `SiriusNotify` | `C:\Python314\python.exe sirius_notify.py` | Локальный notify server (Gmail SMTP) |
| `SiriusWatchdog` | PowerShell `watchdog_v5.2.ps1` | Самовосстановление mini-PC компонентов |

Все задачи настроены:

- запуск при загрузке Windows;
- для `SiriusWatchdog` также есть trigger при входе пользователя `DESKTOP-E50CFQR\User`;
- `StartWhenAvailable=True`;
- restart on failure: `999` попыток, интервал `1 минута`;
- без лимита времени выполнения;
- `MultipleInstances=IgnoreNew`.

Актуальная проверка action watchdog:

```powershell
(Get-ScheduledTask SiriusWatchdog).Actions | Format-List Execute,Arguments,WorkingDirectory
```

Ожидаемо: `-File "C:\Users\User\.claude\Sirius_project\watchdog_v5.2.ps1"`.

### 3. VPS Ubuntu

Основные компоненты:

| Компонент | Путь / сервис | Назначение |
|---|---|---|
| nginx | `/etc/nginx/sites-enabled/sirius` | Внешний HTTP + Basic Auth |
| Basic Auth file | `/etc/nginx/.htpasswd` | Пароль внешнего доступа |
| Healthcheck script | `/usr/local/sbin/sirius-healthcheck` | Проверка связки |
| Healthcheck timer | `sirius-healthcheck.timer` | Запуск healthcheck раз в минуту |
| Healthcheck log | `/var/log/sirius-healthcheck.log` | История проверок |

Порты на VPS:

| Port | Bind | Назначение |
|---|---|---|
| `80` | public | nginx внешний доступ |
| `2222` | `127.0.0.1` | reverse SSH к mini-PC `:22` |
| `8080` | `127.0.0.1` | reverse web tunnel к mini-PC proxy `:8080` |

## Session-sharing proxy

Проблема: Сириус может конфликтовать при нескольких независимых браузерных/monitor-сессиях.

Решение:

1. `SiriusMonitor` авторизуется в Сириусе и пишет session id в `session.txt`.
2. `SiriusProxy` читает `session.txt`.
3. Proxy выставляет браузеру cookie:

```http
Set-Cookie: session=<monitor-session>; Path=/
```

4. API-запросы браузера идут с session monitor’а.
5. Браузер не создаёт отдельную конкурирующую сессию.

## Что было исправлено 2026-05-09–10

1. **2026-05-10:** Почтовый агент (`sirius_notify.py`) перенесён с VPS на mini-PC — теперь работает локально, без зависимости от VPS для отправки уведомлений.
2. Watchdog обновлён до v5.2 — добавлен мониторинг `SiriusNotify`.
3. `sirius_status.ps1` обновлён — отдаёт статус всех 5 задач.
4. **2026-05-09:** Восстановлен reverse tunnel `VPS:2222/8080`.
2. Исправлена задача `SiriusMonitor`: раньше запускала `start_monitor.bat`, который открывал console dashboard; теперь запускает `sirius_monitor_v2.py`.
3. Обновлена авторизация Сириуса в `config.py`.
4. Исправлен `sirius_proxy.py`: добавлены `Content-Length` и `Connection: close`, чтобы браузер не висел на API-ответах.
5. Добавлен session-sharing через cookie monitor session.
6. Добавлен `SiriusWatchdog` на mini-PC; актуальная версия задачи — `watchdog_v5.ps1`.
7. Добавлен `sirius-healthcheck.timer` на VPS.
8. Написан runbook самовосстановления.

## Проверенный рабочий сценарий

1. Пользователь открывает внешний URL.
2. Проходит nginx Basic Auth.
3. Веб-интерфейс Сириуса открывается без отдельного внутреннего login form.
4. В интерфейсе видны:
   - «Зоны объекта»;
   - «Последние события»;
   - нет сообщения «Соединение с панелью потеряно».

Последняя проверка Chrome smoke:

```text
title = "Сириус - Сириус"
loginForm = false
connectionLost = false
API responses = 200
```

## Документы в комплекте

- `README.md` — обзор архитектуры и компонентов.
- `OPERATIONS.md` — эксплуатация и команды проверки.
- `TROUBLESHOOTING.md` — симптомы, причины, восстановление.
- `CHANGELOG.md` — история изменений.

## Важные запреты

- Не выполнять `Stop-Process -Name python -Force` на mini-PC: это убьёт tunnel/proxy/monitor.
- Не удалять `session.txt` без понимания последствий: браузерный доступ использует эту сессию.
- Не выключать `SiriusWatchdog`, иначе самовосстановление mini-PC компонентов пропадёт.
- Не менять action `SiriusWatchdog` обратно на старый `sirius_watchdog.ps1`: active version сейчас `watchdog_v5.2.ps1`.
- Не открывать много независимых браузерных сессий напрямую к Сириусу в обход proxy.
