#!/usr/bin/env python3
"""
Консольный дашборд Сириус — читает state.json и показывает живой статус.
Обновляется каждые 3 секунды. Запускается из start_monitor.bat.
"""

import sys
import io
import os
import json
import time
import datetime
import subprocess

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
except AttributeError:
    pass

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
W = 56  # ширина дашборда


def read_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def task_state(name):
    try:
        r = subprocess.run(
            ["schtasks", "/query", "/tn", name, "/fo", "csv", "/nh"],
            capture_output=True, text=True, timeout=5,
            encoding="cp866", errors="replace"
        )
        if r.returncode == 0:
            parts = r.stdout.strip().strip('"').split('","')
            if len(parts) >= 3:
                return parts[2].strip('"')
    except Exception:
        pass
    return "?"


def fmt_uptime(iso):
    if not iso:
        return "—"
    d = datetime.datetime.now() - datetime.datetime.fromisoformat(iso)
    h, rem = divmod(int(d.total_seconds()), 3600)
    m, s = divmod(rem, 60)
    return f"{h}ч {m}мин" if h else f"{m}мин {s}сек"


def fmt_ago(iso):
    if not iso:
        return "—"
    sec = int((datetime.datetime.now() - datetime.datetime.fromisoformat(iso)).total_seconds())
    return f"{sec} сек назад"


def row(label, value, width=W):
    label = f"  {label}"
    pad = width - len(label) - len(value) - 2
    return f"{label}{' ' * max(pad, 1)}{value}  "


def task_row(label, state):
    ok   = state.lower() in {"running", "выполняется"}
    icon = "[OK]" if ok else "[!!]"
    return row(f"{icon} {label}", state)


def sep(char="─"):
    return char * W


while True:
    os.system("cls")
    s      = read_state()
    tunnel = task_state("SiriusTunnel")
    proxy  = task_state("SiriusProxy")
    now    = datetime.datetime.now().strftime("%d.%m.%Y  %H:%M:%S")

    print(sep("═"))
    title = "  СИРИУС — МОНИТОРИНГ ПОЖАРНОЙ СИГНАЛИЗАЦИИ"
    print(title)
    print(f"  {now}")
    print(sep("═"))
    print(row("Работает:",   fmt_uptime(s.get("start_time"))))
    print(row("Опрос:",      fmt_ago(s.get("last_poll_time"))))
    print(row("Событие:",    f"#{s.get('last_index','—')}"))
    print(sep())
    print(task_row("SSH туннель:", tunnel))
    print(task_row("Прокси:     ", proxy))
    print(sep())

    events = s.get("recent_events", [])
    if events:
        print("  ПОСЛЕДНИЕ СОБЫТИЯ")
        print(f"  {'ВРЕМЯ':<8} {'ТИП':<16} {'СОБЫТИЕ':<22} {'ЗОНА'}")
        print(sep("·"))
        for ev in reversed(events[-8:]):
            alarm = " !" if ev.get("alarm") else "  "
            t     = str(ev.get("time", ""))[:8]
            cname = str(ev.get("class_name", ""))[:14]
            ename = str(ev.get("event", ""))[:20]
            zone  = str(ev.get("zone", ""))[:12]
            print(f"{alarm}{t:<8} {cname:<16} {ename:<22} {zone}")
    else:
        print("  Событий пока не зафиксировано.")

    print(sep("═"))
    print("  Обновление каждые 3 сек.  Ctrl+C для выхода.")

    time.sleep(3)
