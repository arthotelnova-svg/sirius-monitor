#!/usr/bin/env python3
"""
Sirius Fire Alarm Monitor v2
Опрашивает веб-интерфейс Сириуса (Болид) и отправляет email-уведомления при тревоге.

Авторизация реверс-инженерена из script.js:
  1. Генерируем session ID: md5(random)[:-1] → 31 символ
  2. POST /login  body: {"user":"admin","password":"12345","session":"<id>"}
  3. Все запросы: ?session=<id>
  4. При 401 — переавторизация

Карта кодов (из живых данных):
  state_class 1  → Пожар / Пожар 2
  state_class 4  → Неисправность
  state_class 8  → Восстановление
  state_class 10 → Прочее (идентификация, вкл/выкл выходов)
  state_class 0  → ИУ в рабочем состоянии
"""

import requests
import hashlib
import random
import time
import json
import sys
import io
import os
import logging
import datetime

# UTF-8 вывод на Windows (безопасно — в Планировщике нет консоли)
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
except AttributeError:
    pass
try:
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
except AttributeError:
    pass

# Логирование в файл рядом со скриптом (UTF-8)
_log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monitor.log")
_handlers = [logging.FileHandler(_log_path, encoding="utf-8")]
try:
    _handlers.append(logging.StreamHandler(sys.stderr))
except Exception:
    pass
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    datefmt="%d.%m.%Y %H:%M:%S",
    handlers=_handlers,
)
log = logging.getLogger("sirius")

from config import (
    SIRIUS_HOST, USERNAME, PASSWORD, POLL_INTERVAL,
    SMS_NOTIFY_URL, SMS_NOTIFY_TOKEN,
)

# Файл для передачи session ID прокси (чтобы браузер мог подключаться)
SESSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session.txt")
STATE_FILE   = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")

# ============================================================
# EMAIL (через HTTP relay на VPS → Gmail SMTP)
# ============================================================

def send_sms(text):
    """Отправляет email через notify-сервер на VPS (тот шлёт через Gmail SMTP)."""
    clean = text.replace("<b>", "").replace("</b>", "")
    try:
        resp = requests.post(
            SMS_NOTIFY_URL,
            json={"text": clean},
            headers={"X-Token": SMS_NOTIFY_TOKEN},
            timeout=10,
        )
        if resp.status_code == 200:
            log.info("[SMS] Отправлено через VPS")
        else:
            log.error(f"[SMS] VPS вернул {resp.status_code}")
    except Exception as e:
        log.error(f"[SMS] Ошибка запроса к VPS: {e}")

# ============================================================
# КОНФИГУРАЦИЯ КОДОВ СОБЫТИЙ
# ============================================================

STATE_CLASSES = {
    1:  {"name": "пожар",          "emoji": "🔥", "alarm": True},
    4:  {"name": "неисправность",  "emoji": "⚠️",  "alarm": False},
    8:  {"name": "восстановление", "emoji": "✅", "alarm": False},
    10: {"name": "прочее",         "emoji": "ℹ️",  "alarm": False},
    0:  {"name": "норма",          "emoji": "✅", "alarm": False},
}

ALARM_CLASSES = {1}

# ============================================================
# КЛИЕНТ СИРИУСА
# ============================================================

class SiriusClient:
    def __init__(self, host, user, password):
        self.host = host.rstrip("/")
        self.user = user
        self.password = password
        self.session_id = None
        self.http = requests.Session()
        # Сириус закрывает keep-alive через 5 сек — отключаем переиспользование соединений
        self.http.headers.update({"Connection": "close"})

    def _generate_session_id(self):
        """Генерация session ID как в script.js: md5(random)[:-1] → 31 символ"""
        random_str = str(random.random())
        md5_hash = hashlib.md5(random_str.encode()).hexdigest()
        return md5_hash[:-1]  # 31 символ

    def login(self):
        """POST /login с JSON body"""
        self.session_id = self._generate_session_id()
        url = f"{self.host}/login"
        payload = {
            "user": self.user,
            "password": self.password,
            "session": self.session_id,
        }
        try:
            resp = self.http.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                log.info(f"[AUTH] Авторизация успешна, session={self.session_id[:8]}...")
                # Записываем session ID для прокси (разделяемый доступ с браузером)
                try:
                    with open(SESSION_FILE, "w", encoding="utf-8") as f:
                        f.write(self.session_id)
                except Exception as _e:
                    log.warning(f"[AUTH] Не удалось записать session.txt: {_e}")
                return True
            else:
                log.error(f"[AUTH] Ошибка авторизации: {resp.status_code} {resp.text[:100]}")
                return False
        except Exception as e:
            log.error(f"[AUTH] Ошибка подключения: {e}")
            return False

    def _api_get(self, path, params=None):
        """GET запрос с session ID, переавторизация при 401"""
        if not self.session_id:
            self.login()

        if params is None:
            params = {}
        params["session"] = self.session_id

        url = f"{self.host}{path}"
        try:
            resp = self.http.get(url, params=params, timeout=10)
            if resp.status_code == 401:
                log.warning("[AUTH] 401, переавторизация...")
                if self.login():
                    params["session"] = self.session_id
                    resp = self.http.get(url, params=params, timeout=10)
                else:
                    return None
            if resp.status_code == 200:
                return resp.content.decode("utf-8", errors="replace")
            else:
                log.warning(f"[API] {path} -> {resp.status_code}")
                return None
        except Exception as e:
            log.error(f"[API] Ошибка: {e}")
            return None

    def get_last_index(self):
        """GET /events/last_index — индекс последнего события"""
        data = self._api_get("/events/last_index")
        if data:
            try:
                parsed = json.loads(data)
                if isinstance(parsed, dict):
                    return int(parsed.get("index", parsed.get("last_index", 0)))
                return int(parsed)
            except (ValueError, TypeError):
                try:
                    return int(data.strip())
                except:
                    return None
        return None

    def get_events(self, idx, cnt=10):
        """GET /events/read/{idx}/{cnt} — получить пачку событий"""
        data = self._api_get(f"/events/read/{idx}/{cnt}")
        if data:
            try:
                return json.loads(data)
            except json.JSONDecodeError:
                return None
        return None


# ============================================================
# ПАРСИНГ СОБЫТИЙ
# ============================================================

def parse_event(raw_event):
    """
    Преобразует сырое событие из API в удобный формат.
    Реальный формат Сириуса — массив:
    [index, time, event, element, zone, user, address, state_class, ...]
    """
    if isinstance(raw_event, (list, tuple)):
        if len(raw_event) < 8:
            return None
        ev = {
            "index":       raw_event[0],
            "time":        raw_event[1],
            "event":       raw_event[2],
            "element":     raw_event[3],
            "zone":        raw_event[4],
            "user":        raw_event[5],
            "address":     raw_event[6],
            "state_class": raw_event[7],
        }
    elif isinstance(raw_event, dict):
        ev = raw_event
    else:
        return None

    try:
        state_class = int(ev.get("state_class", -1))
    except (ValueError, TypeError):
        state_class = -1

    state_info = STATE_CLASSES.get(
        state_class,
        {"name": f"неизвестный ({state_class})", "emoji": "❓", "alarm": False}
    )
    is_alarm = state_class in ALARM_CLASSES

    return {
        "time":        ev.get("time", ""),
        "event":       ev.get("event", ""),
        "element":     ev.get("element", ""),
        "zone":        ev.get("zone", ""),
        "user":        ev.get("user", ""),
        "address":     ev.get("address", ""),
        "state_class": state_class,
        "class_name":  state_info["name"],
        "emoji":       state_info["emoji"],
        "alarm":       is_alarm,
        "index":       ev.get("index", 0),
    }


# ============================================================
# ОСНОВНОЙ ЦИКЛ МОНИТОРИНГА
# ============================================================

def monitor(client):
    """Поллинг новых событий"""
    last_known_index = None
    fail_count = 0

    log.info("[MONITOR] Запуск мониторинга...")
    log.info(f"[MONITOR] Тревожные классы: {ALARM_CLASSES}")
    log.info(f"[MONITOR] Интервал опроса: {POLL_INTERVAL} сек")

    while True:
        try:
            current_index = client.get_last_index()

            _state["last_poll_time"] = datetime.datetime.now()
            if current_index is not None:
                _state["last_index"] = current_index
            _write_state()

            if current_index is None:
                fail_count += 1
                log.warning(f"[MONITOR] Не удалось получить last_index (сбой {fail_count})...")
                if fail_count >= 3:
                    log.warning("[MONITOR] Переавторизация после серии сбоев...")
                    client.login()
                    fail_count = 0
                time.sleep(POLL_INTERVAL)
                continue

            fail_count = 0

            if last_known_index is None:
                last_known_index = current_index
                log.info(f"[MONITOR] Начальный индекс: {current_index}")
                log.info("[MONITOR] Ожидание новых событий...")

            elif current_index > last_known_index:
                count = current_index - last_known_index
                log.info(f"[MONITOR] Новых событий: {count}")

                events_raw = client.get_events(idx=last_known_index + 1, cnt=count)

                if events_raw:
                    if isinstance(events_raw, list):
                        events_list = events_raw
                    elif isinstance(events_raw, dict) and "events" in events_raw:
                        events_list = events_raw["events"]
                    elif isinstance(events_raw, dict):
                        events_list = [events_raw]
                    else:
                        events_list = []

                    for raw_ev in events_list:
                        parsed = parse_event(raw_ev)
                        if parsed:
                            print(json.dumps(parsed, ensure_ascii=False))
                            sys.stdout.flush()
                            # Сохраняем в список последних событий
                            _state["recent_events"].append(parsed)
                            if len(_state["recent_events"]) > 20:
                                _state["recent_events"] = _state["recent_events"][-20:]

                            if parsed["alarm"]:
                                msg = (
                                    f"{parsed['emoji']} {parsed['event']}\n"
                                    f"Зона: {parsed['zone']}\n"
                                    f"Элемент: {parsed['element']}\n"
                                    f"Время: {parsed['time']}"
                                )
                                send_sms(msg)
                                log.info(f"[EMAIL] Отправлено: {parsed['event']} | {parsed['zone']}")

                last_known_index = current_index

        except KeyboardInterrupt:
            log.info("[MONITOR] Остановлен.")
            break
        except Exception as e:
            log.error(f"[MONITOR] Ошибка: {e}")

        time.sleep(POLL_INTERVAL)


# ============================================================
# СОСТОЯНИЕ (для /status команды)
# ============================================================

_state = {
    "start_time":      None,   # когда запустился монитор
    "last_poll_time":  None,   # время последнего успешного опроса Сириуса
    "last_index":      None,   # последний известный индекс событий
    "recent_events":   [],     # последние 20 событий для дашборда
}


def _write_state():
    """Сохраняет текущее состояние в state.json для дашборда и консоли."""
    try:
        data = {
            "start_time":     _state["start_time"].isoformat() if _state["start_time"] else None,
            "last_poll_time": _state["last_poll_time"].isoformat() if _state["last_poll_time"] else None,
            "last_index":     _state["last_index"],
            "recent_events":  _state["recent_events"][-20:],
        }
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except Exception:
        pass


# ============================================================
# ТОЧКА ВХОДА
# ============================================================

if __name__ == "__main__":
    log.info("=" * 50)
    log.info("  Sirius Fire Alarm Monitor v2")
    log.info("  Коды: 1=пожар (email)  остальные=только лог")
    log.info("         8=восстановление  0=норма")
    log.info("=" * 50)

    _state["start_time"] = datetime.datetime.now()

    client = SiriusClient(SIRIUS_HOST, USERNAME, PASSWORD)

    # Попытки авторизации с паузами (Сириус может быть занят после перезапуска)
    for attempt in range(1, 11):
        if client.login():
            break
        log.warning(f"[AUTH] Попытка {attempt}/10 не удалась, ожидание 20 сек...")
        time.sleep(20)
    else:
        log.error("[FATAL] Не удалось авторизоваться в Сириусе после 10 попыток!")
        sys.exit(1)

    monitor(client)
