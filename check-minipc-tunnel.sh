#!/usr/bin/env bash
# check-minipc-tunnel.sh — Watchdog for minipc reverse SSH tunnel
# Проверяет, жив ли туннель к minipc (localhost:2222)
# Если нет — отправляет Telegram-уведомление
# Запуск: каждые 5-15 минут через cron

MINIPC_HOST="minipc"
MINIPC_PORT="2222"
TIMEOUT="5"
STATE_FILE="/tmp/.minipc-tunnel-state"

# Test SSH connectivity
if ssh -p "$MINIPC_PORT" -o ConnectTimeout="$TIMEOUT" -o BatchMode=yes \
    User@localhost "echo OK" 2>/dev/null | grep -q "OK"; then
    # Tunnel is UP
    if [ -f "$STATE_FILE" ] && [ "$(cat "$STATE_FILE")" = "down" ]; then
        echo "🟢 Tunnel to minipc restored"
        echo "up" > "$STATE_FILE"
    elif [ ! -f "$STATE_FILE" ]; then
        echo "up" > "$STATE_FILE"
    fi
    exit 0
else
    # Tunnel is DOWN
    LAST_STATE="unknown"
    [ -f "$STATE_FILE" ] && LAST_STATE=$(cat "$STATE_FILE")

    if [ "$LAST_STATE" != "down" ]; then
        # First detection or recovered then failed again
        TIMESTAMP=$(date '+%Y-%m-%d %H:%M')
        cat <<NOTIFY
🔴 **Minipc tunnel DOWN** | ${TIMESTAMP}

SSH to localhost:${MINIPC_PORT} failed (timeout ${TIMEOUT}s).

Possible causes:
- minipc rebooted
- ssh_tunnel.py crashed
- Network issue

Action needed: restart ssh_tunnel.py on minipc:
  ssh -p 22222 root@193.242.109.68  # from somewhere else
  # or physically access minipc
NOTIFY
        echo "down" > "$STATE_FILE"
    fi
    exit 1
fi
