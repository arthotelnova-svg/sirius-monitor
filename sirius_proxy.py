#!/usr/bin/env python3
"""
Простой HTTP reverse proxy: слушает на 0.0.0.0:8080, пробрасывает на Сириус.
Дополнительно: GET /dashboard — веб-дашборд состояния системы.

Session sharing: перехватывает POST /login от браузера, подставляет session монитора.
"""

import sys
import io
import re
import os
import json
import time
import datetime
import subprocess
from socketserver import ThreadingMixIn
from http.server import HTTPServer, BaseHTTPRequestHandler
import requests
from config import SIRIUS_HOST

LISTEN_HOST  = "0.0.0.0"
LISTEN_PORT  = 8080
SESSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session.txt")
STATE_FILE   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
except AttributeError:
    pass


# ── helpers ──────────────────────────────────────────────────

def _get_monitor_session():
    try:
        with open(SESSION_FILE, encoding="utf-8") as f:
            s = f.read().strip()
            return s if s else None
    except Exception:
        return None


def _inject_session(path):
    monitor_session = _get_monitor_session()
    if monitor_session:
        path = re.sub(r'session=[^&\s#]*', f'session={monitor_session}', path)
    return path


def _read_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _task_state(name):
    try:
        r = subprocess.run(
            ["schtasks", "/query", "/tn", name, "/fo", "csv", "/nh"],
            capture_output=True, text=True, timeout=5, encoding="cp866", errors="replace"
        )
        if r.returncode == 0:
            parts = r.stdout.strip().strip('"').split('","')
            if len(parts) >= 3:
                return parts[2].strip('"')
    except Exception:
        pass
    return "?"


def _fmt_uptime(iso):
    if not iso:
        return "—"
    d = datetime.datetime.now() - datetime.datetime.fromisoformat(iso)
    h, rem = divmod(int(d.total_seconds()), 3600)
    m, s = divmod(rem, 60)
    return f"{h}ч {m}мин" if h else f"{m}мин {s}сек"


def _fmt_ago(iso):
    if not iso:
        return "—"
    sec = int((datetime.datetime.now() - datetime.datetime.fromisoformat(iso)).total_seconds())
    if sec < 10:
        return f'<span style="color:#3fb950">{sec} сек назад</span>'
    if sec < 30:
        return f'{sec} сек назад'
    return f'<span style="color:#f85149">{sec} сек назад</span>'


def _status_badge(state):
    ok = state.lower() in {"running", "выполняется"}
    color = "#3fb950" if ok else "#f85149"
    icon  = "●" if ok else "●"
    return f'<span style="color:{color}">{icon} {state}</span>'


# ── dashboard HTML ────────────────────────────────────────────

def _monitor_running():
    state = _task_state("SiriusMonitor")
    return state.lower() in {"running", "выполняется"}


def _control_monitor(action):
    """Запускает или останавливает задачу SiriusMonitor."""
    cmd = {
        "start": ["schtasks", "/run",  "/tn", "SiriusMonitor"],
        "stop":  ["schtasks", "/end",  "/tn", "SiriusMonitor"],
    }.get(action)
    if not cmd:
        return False
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def _build_dashboard():
    s        = _read_state()
    tunnel   = _task_state("SiriusTunnel")
    proxy    = _task_state("SiriusProxy")
    monitor  = _task_state("SiriusMonitor")
    running  = monitor.lower() in {"running", "выполняется"}
    now      = datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    uptime   = _fmt_uptime(s.get("start_time")) if running else "— остановлен —"
    ago      = _fmt_ago(s.get("last_poll_time"))
    idx      = s.get("last_index") or "—"
    events   = s.get("recent_events", [])

    uptime_color = "#3fb950" if running else "#f85149"

    btn_label = "⏹ Остановить мониторинг" if running else "▶ Запустить мониторинг"
    btn_action = "stop" if running else "start"
    btn_color  = "#b91c1c" if running else "#166534"
    btn_border = "#f85149" if running else "#3fb950"

    rows = ""
    for ev in reversed(events[-15:]):
        alarm_style = ' style="background:#1f1a1a"' if ev.get("alarm") else ""
        rows += (
            f"<tr{alarm_style}>"
            f"<td>{ev.get('time','')}</td>"
            f"<td>{ev.get('emoji','')} {ev.get('event','')}</td>"
            f"<td>{ev.get('zone','')}</td>"
            f"<td>{ev.get('element','')}</td>"
            f"<td>{ev.get('class_name','')}</td>"
            f"</tr>"
        )
    if not rows:
        rows = '<tr><td colspan="5" style="color:#8b949e;text-align:center">Событий пока не было</td></tr>'

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="refresh" content="5">
  <title>Сириус — Дашборд</title>
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:'Courier New',monospace;background:#0d1117;color:#c9d1d9;padding:20px;font-size:14px}}
    h1{{color:#ff6b6b;margin-bottom:4px;font-size:1.4em}}
    .sub{{color:#8b949e;font-size:.8em;margin-bottom:18px}}
    .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:12px}}
    .card{{background:#161b22;border:1px solid #30363d;border-radius:6px;padding:14px}}
    .ct{{font-size:.7em;color:#8b949e;text-transform:uppercase;margin-bottom:6px}}
    .cv{{font-size:1.25em;font-weight:bold}}
    .section{{color:#8b949e;font-size:.75em;text-transform:uppercase;margin:18px 0 8px}}
    table{{width:100%;border-collapse:collapse;background:#161b22;border-radius:6px;overflow:hidden}}
    th{{background:#21262d;color:#8b949e;font-size:.75em;text-transform:uppercase;padding:8px 12px;text-align:left}}
    td{{padding:7px 12px;border-bottom:1px solid #21262d;font-size:.88em}}
    tr:last-child td{{border-bottom:none}}
    tr:hover td{{background:#1c2128}}
    .btn{{display:inline-block;padding:10px 24px;border-radius:6px;border:1px solid;
          font-family:'Courier New',monospace;font-size:14px;font-weight:bold;
          cursor:pointer;transition:opacity .15s}}
    .btn:hover{{opacity:.8}}
    .btn:disabled{{opacity:.4;cursor:not-allowed}}
    #msg{{margin-left:14px;font-size:.85em;color:#8b949e;vertical-align:middle}}
  </style>
</head>
<body>
  <h1>🔥 Сириус — Мониторинг</h1>
  <div class="sub">Обновлено: {now} &nbsp;·&nbsp; автообновление каждые 5 сек</div>

  <div class="grid">
    <div class="card"><div class="ct">Монитор работает</div><div class="cv" style="color:{uptime_color}">{uptime}</div></div>
    <div class="card"><div class="ct">Последний опрос</div><div class="cv">{ago}</div></div>
    <div class="card"><div class="ct">Последнее событие</div><div class="cv">#{idx}</div></div>
  </div>

  <div class="grid">
    <div class="card"><div class="ct">Монитор</div><div class="cv">{_status_badge(monitor)}</div></div>
    <div class="card"><div class="ct">SSH туннель</div><div class="cv">{_status_badge(tunnel)}</div></div>
    <div class="card"><div class="ct">Прокси</div><div class="cv">{_status_badge(proxy)}</div></div>
  </div>

  <div style="margin:16px 0">
    <button class="btn" id="ctrlBtn"
      style="background:{btn_color};border-color:{btn_border};color:#fff"
      onclick="doControl('{btn_action}')">
      {btn_label}
    </button>
    <span id="msg"></span>
  </div>

  <div class="section">Последние события</div>
  <table>
    <tr><th>Время</th><th>Событие</th><th>Зона</th><th>Элемент</th><th>Тип</th></tr>
    {rows}
  </table>

  <script>
    function doControl(action) {{
      var btn = document.getElementById('ctrlBtn');
      var msg = document.getElementById('msg');
      btn.disabled = true;
      msg.textContent = action === 'stop' ? 'Останавливаю...' : 'Запускаю...';
      fetch('/control', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{action: action}})
      }})
      .then(function(r) {{ return r.json(); }})
      .then(function(d) {{
        msg.textContent = d.ok ? 'Готово, обновляю...' : 'Ошибка: ' + d.error;
        if (d.ok) setTimeout(function() {{ location.reload(); }}, 2500);
        else btn.disabled = false;
      }})
      .catch(function() {{
        msg.textContent = 'Ошибка соединения';
        btn.disabled = false;
      }});
    }}
  </script>
</body>
</html>"""
    return html.encode("utf-8")


# ── proxy handler ─────────────────────────────────────────────

class SiriusProxyHandler(BaseHTTPRequestHandler):

    def do_request(self):
        # Дашборд
        if self.command == "GET" and self.path.rstrip("/") in ("/dashboard", "/dashboard/"):
            body = _build_dashboard()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            monitor_session = _get_monitor_session()
            if monitor_session:
                self.send_header("Set-Cookie", f"session={monitor_session}; Path=/")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length) if length else None

        # Управление монитором: POST /control {"action": "start"|"stop"}
        if self.command == "POST" and self.path.rstrip("/") == "/control":
            try:
                req   = json.loads(body or b"{}")
                action = req.get("action", "")
                ok    = _control_monitor(action)
                resp  = json.dumps({"ok": ok, "action": action}).encode()
            except Exception as e:
                resp = json.dumps({"ok": False, "error": str(e)}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)
            return

        # Перехватываем POST /login — возвращаем 200 без обращения к Сириусу
        if self.command == "POST" and re.match(r'^/login(\?.*)?$', self.path):
            monitor_session = _get_monitor_session()
            if monitor_session:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Set-Cookie", f"session={monitor_session}; Path=/")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")
                return

        # Все остальные запросы — заменяем session и проксируем
        path = _inject_session(self.path)
        url  = SIRIUS_HOST + path

        skip = {"host", "connection", "transfer-encoding", "keep-alive",
                "proxy-authenticate", "proxy-authorization", "te", "trailers", "upgrade"}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in skip}

        last_err = None
        # Retry только для GET — повтор POST может задвоить действие
        max_attempts = 2 if self.command == "GET" else 1
        for attempt in range(max_attempts):   # GET: 2×12с=~25с макс; POST/др: 1×12с
            try:
                resp = requests.request(
                    method=self.command, url=url, headers=headers,
                    data=body, allow_redirects=False, timeout=12,
                )
                self.send_response(resp.status_code)
                # Oryx/Sirius may keep upstream connections open without a useful
                # Content-Length. Add explicit length/close for browsers.
                skip_resp = {"transfer-encoding", "connection", "keep-alive", "content-length"}
                for k, v in resp.headers.items():
                    if k.lower() not in skip_resp:
                        self.send_header(k, v)
                monitor_session = _get_monitor_session()
                if monitor_session:
                    self.send_header("Set-Cookie", f"session={monitor_session}; Path=/")
                self.send_header("Content-Length", str(len(resp.content)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(resp.content)
                self.close_connection = True
                return
            except requests.exceptions.Timeout:
                last_err = "Сириус не отвечает (таймаут)"
                time.sleep(1)
            except Exception as e:
                last_err = str(e)
                break
        self.send_error(502, f"Proxy error: {last_err}")

    do_GET = do_POST = do_PUT = do_DELETE = do_request

    def log_message(self, fmt, *args):
        import datetime as _dt
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "proxy_debug.log"),
                      "a", encoding="utf-8") as f:
                f.write(f"{_dt.datetime.now():%H:%M:%S} {self.command} {self.path}\n")
        except Exception:
            pass


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


if __name__ == "__main__":
    print(f"[PROXY] Запуск на {LISTEN_HOST}:{LISTEN_PORT} → {SIRIUS_HOST}", flush=True)
    print(f"[PROXY] Дашборд: http://localhost:{LISTEN_PORT}/dashboard", flush=True)
    server = ThreadedHTTPServer((LISTEN_HOST, LISTEN_PORT), SiriusProxyHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("[PROXY] Остановлен.")
