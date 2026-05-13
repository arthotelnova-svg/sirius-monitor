# Sirius Monitor — дополнение: VPS-side tunnel watchdog

Создан 13.05.2026 для стабильного SSH-доступа к minipc.

## Проблема

Reverse tunnel от minipc к VPS поддерживается `ssh_tunnel.py` на Windows.
При падении туннеля (reboot minipc, обрыв сети, crash скрипта) VPS теряет доступ.
Раньше не было автоматического обнаружения этой ситуации.

## Решение

### 1. VPS-side watchdog (`check-minipc-tunnel.sh`)

- Запускается каждые 5 минут через Hermes cronjob `minipc-tunnel-watchdog`
- Пытается SSH к `localhost:2222` (reverse tunnel)
- При первой неудаче — отправляет Telegram-уведомление
- При восстановлении — отправляет уведомление о восстановлении
- Хранит состояние в `/tmp/.minipc-tunnel-state` (state machine: up/down)

### 2. Minipc-side scheduled task (`SiriusTunnel`)

- Запуск: при старте системы, от SYSTEM, с высшим приоритетом
- Команда: `cmd.exe /c cd /d C:\Users\User\.claude\Sirius_project && C:\Python314\python.exe ssh_tunnel.py`
- Авто-восстановление внутри `ssh_tunnel.py`: reconnect через 15 секунд

## Схема

```
minipc (Windows)
  └─ ssh_tunnel.py ──reverse tunnel──▶ VPS:2222 ──▶ minipc:22
                                         │
                                    check-minipc-tunnel.sh
                                         │
                                    └─ каждые 5 мин
                                    └─ алерт в Telegram при падении

VPS (Hermes agent)
  └─ sirius_to_vault.py ──через tunnel──▶ state.json + watchdog_state.json
```

## Проверка

```bash
# На VPS — проверка туннеля
ssh -p 2222 User@localhost "hostname"

# На VPS — лог туннеля с minipc
ssh -p 2222 User@localhost "type C:\Users\User\.claude\Sirius_project\tunnel.log"
```
