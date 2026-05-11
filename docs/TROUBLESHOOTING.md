# Sirius Troubleshooting

## Симптом: внешний URL не открывается вообще

### Возможные причины

- VPS недоступен.
- nginx остановлен.
- Firewall/DNS/маршрут.

### Проверка на VPS

```bash
systemctl status nginx
ss -lntp | grep ':80\b'
curl -I http://127.0.0.1/
```

### Восстановление

```bash
nginx -t
systemctl reload nginx
systemctl restart nginx
```

## Симптом: nginx показывает 401

Это нормально, если не введён Basic Auth.

Если правильный пароль не подходит:

```bash
cat /etc/nginx/.htpasswd | cut -d: -f1
```

Переустановить пароль по инструкции в `OPERATIONS.md`.

## Симптом: nginx показывает 502 Bad Gateway

### Что значит

nginx жив, но не может достучаться до `127.0.0.1:8080` на VPS. Обычно это значит, что reverse tunnel или `SiriusProxy` упал.

### Проверка

На VPS:

```bash
ss -lntp | grep -E ':(2222|8080)\b'
tail -50 /var/log/sirius-healthcheck.log
```

На mini-PC:

```powershell
Get-ScheduledTask SiriusTunnel,SiriusProxy,SiriusWatchdog | Select TaskName,State
Get-Content C:\Users\User\.claude\Sirius_project\tunnel.log -Tail 80
Get-Content C:\Users\User\.claude\Sirius_project\proxy_debug.log -Tail 80
```

### Восстановление

Если есть SSH к mini-PC:

```powershell
Start-ScheduledTask SiriusTunnel
Start-ScheduledTask SiriusProxy
Start-ScheduledTask SiriusWatchdog
```

Если SSH нет, нужен локальный доступ к mini-PC или ожидание автозапуска после перезагрузки.

## Симптом: страница Сириуса открылась, но красное «Соединение с панелью потеряно»

### Возможные причины

- Proxy завис на API-ответах.
- Сессия Сириуса устарела.
- Monitor не обновляет `session.txt` / `state.json`.
- Сириус занят другой независимой сессией.

### Проверка

```powershell
Get-ScheduledTask SiriusMonitor,SiriusProxy | Select TaskName,State
Get-Content C:\Users\User\.claude\Sirius_project\state.json
Get-Item C:\Users\User\.claude\Sirius_project\session.txt
Get-Content C:\Users\User\.claude\Sirius_project\monitor.log -Tail 80
```

### Восстановление

```powershell
Stop-ScheduledTask SiriusProxy
Start-ScheduledTask SiriusProxy
Stop-ScheduledTask SiriusMonitor
Start-ScheduledTask SiriusMonitor
```

Затем закрыть старые вкладки браузера и открыть внешний URL заново.

## Симптом: `SiriusMonitor` Ready/Stopped

### Проверка

```powershell
Get-ScheduledTaskInfo SiriusMonitor
Get-Content C:\Users\User\.claude\Sirius_project\monitor.log -Tail 100
```

### Частые причины

- Неверный пароль Сириуса в `config.py` → `401 Authorization required`.
- Сириус недоступен по Ethernet.
- API Сириуса завис/перегружен.

### Восстановление

```powershell
Start-ScheduledTask SiriusMonitor
```

Если в логе `401`, обновить пароль Сириуса в `config.py`.

## Симптом: healthcheck пишет `state stale`

`state.json` давно не обновлялся — monitor не polling’ит Сириус.

Проверить:

```powershell
Get-Content C:\Users\User\.claude\Sirius_project\state.json
Get-Content C:\Users\User\.claude\Sirius_project\monitor.log -Tail 100
```

Восстановить:

```powershell
Stop-ScheduledTask SiriusMonitor
Start-ScheduledTask SiriusMonitor
```

## Симптом: healthcheck пишет `watchdog not running`

На mini-PC:

```powershell
Start-ScheduledTask SiriusWatchdog
Get-Content C:\Users\User\.claude\Sirius_project\watchdog.log -Tail 50
```

Если задача не стартует — проверить синтаксис:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\User\.claude\Sirius_project\watchdog_v5.ps1
```

Проверить, что Scheduled Task смотрит на актуальную версию:

```powershell
(Get-ScheduledTask SiriusWatchdog).Actions | Format-List Execute,Arguments,WorkingDirectory
Get-ScheduledTaskInfo SiriusWatchdog | Format-List LastRunTime,LastTaskResult
```

Ожидаемо: `-File "C:\Users\User\.claude\Sirius_project\watchdog_v5.ps1"`. Код `LastTaskResult = 267009` для watchdog в состоянии `Running` нормален.

## Симптом: mini-PC перезагрузился

Ожидаемое поведение:

1. Windows boot.
2. Планировщик запускает `SiriusTunnel`, `SiriusProxy`, `SiriusMonitor`, `SiriusWatchdog`.
3. Tunnel поднимает VPS listeners `2222/8080`.
4. Healthcheck на VPS через 1–2 минуты пишет `OK`.

Проверка VPS:

```bash
ss -lntp | grep -E ':(2222|8080)\b'
tail -20 /var/log/sirius-healthcheck.log
```

## Что нельзя делать

```powershell
Stop-Process -Name python -Force
```

Это убьёт сразу несколько компонентов. Вместо этого перезапускать конкретную scheduled task.
