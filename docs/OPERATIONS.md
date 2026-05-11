# Sirius Operations

## Ежедневная проверка

### Снаружи

1. Открыть внешний URL.
2. Пройти nginx Basic Auth.
3. Убедиться, что открыт интерфейс `Сириус - Сириус`.
4. Проверить отсутствие красного сообщения «Соединение с панелью потеряно».

### VPS

```bash
systemctl status sirius-healthcheck.timer
tail -50 /var/log/sirius-healthcheck.log
ss -lntp | grep -E ':(2222|8080)\b'
curl -u <nginx-user>:<nginx-password> -I http://127.0.0.1/
```

Ожидаемо:

- `sirius-healthcheck.timer` active;
- в healthcheck log есть свежие `OK`;
- `127.0.0.1:2222` слушает;
- `127.0.0.1:8080` слушает;
- curl даёт `200` с корректным паролем или `401` без пароля.

### mini-PC через VPS

```bash
ssh minipc
```

Далее PowerShell:

```powershell
Get-ScheduledTask SiriusMonitor,SiriusProxy,SiriusTunnel,SiriusWatchdog,SiriusNotify | Select TaskName,State
(Get-ScheduledTask SiriusWatchdog).Actions | Format-List Execute,Arguments,WorkingDirectory
Get-ScheduledTaskInfo SiriusWatchdog | Format-List LastRunTime,LastTaskResult
Get-Content C:\Users\User\.claude\Sirius_project\watchdog.log -Tail 50
Get-Content C:\Users\User\.claude\Sirius_project\state.json
```

Ожидаемо:

```text
SiriusMonitor  Running
SiriusProxy    Running
SiriusTunnel   Running
SiriusWatchdog Running
SiriusNotify   Running
```

`state.json.last_poll_time` должен быть свежим. Обычно обновляется каждые несколько секунд.

`SiriusWatchdog` должен запускать `watchdog_v5.2.ps1`. `LastTaskResult = 267009` для него означает, что задача сейчас выполняется; это нормально.

## Перезапуск компонентов

Использовать только task-level restart.

### Monitor

```powershell
Stop-ScheduledTask SiriusMonitor
Start-ScheduledTask SiriusMonitor
```

### Proxy

```powershell
Stop-ScheduledTask SiriusProxy
Start-ScheduledTask SiriusProxy
```

### Tunnel

Осторожно: остановка tunnel может оборвать удалённый доступ.

```powershell
Stop-ScheduledTask SiriusTunnel
Start-ScheduledTask SiriusTunnel
```

### Watchdog

```powershell
Stop-ScheduledTask SiriusWatchdog
Start-ScheduledTask SiriusWatchdog
```

### Notify

```powershell
Stop-ScheduledTask SiriusNotify
Start-ScheduledTask SiriusNotify
```

## Изменение внешнего nginx пароля

На VPS:

```bash
printf 'admin:%s\n' "$(openssl passwd -apr1 '<new-password>')" > /etc/nginx/.htpasswd
chown root:www-data /etc/nginx/.htpasswd
chmod 640 /etc/nginx/.htpasswd
nginx -t
systemctl reload nginx
```

После смены пароля обновить `/usr/local/sbin/sirius-healthcheck`, переменную `AUTH`, иначе healthcheck начнёт писать FAIL.

## Изменение пароля Сириуса

На mini-PC в `C:\Users\User\.claude\Sirius_project\config.py` обновить значение `PASSWORD`, затем:

```powershell
Stop-ScheduledTask SiriusMonitor
Start-ScheduledTask SiriusMonitor
```

Проверить `monitor.log`, что авторизация успешна, и `state.json`, что polling идёт.

## Проверка healthcheck вручную

На VPS:

```bash
/usr/local/sbin/sirius-healthcheck
echo $?
tail -20 /var/log/sirius-healthcheck.log
```

`0` = OK, `1` = FAIL.

## Browser smoke test

Минимальные признаки работоспособности:

- заголовок страницы: `Сириус - Сириус`;
- нет login form;
- нет connection lost;
- есть «Зоны объекта» и «Последние события».
