#!/usr/bin/env python3
"""
Sirius Notify Server — запущен на mini-PC локально.
Принимает POST /notify от sirius_monitor_v2.py и отправляет email через SMTP.
"""
import json, smtplib, ssl, logging, sys
from http.server import HTTPServer, BaseHTTPRequestHandler

LISTEN_HOST   = "127.0.0.1"
LISTEN_PORT   = 8181
SECRET_TOKEN  = "Sirius2026sms"

from config import SMTP_HOST, SMTP_PORT, GMAIL_USER, GMAIL_PASS, SMS_RECIPIENTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    datefmt="%d.%m.%Y %H:%M:%S", stream=sys.stdout)
log = logging.getLogger("notify")


def send_email_sms(text):
    ctx = ssl.create_default_context()
    for recipient in SMS_RECIPIENTS:
        try:
            from email.mime.text import MIMEText
            msg = MIMEText(text, "plain", "utf-8")
            msg["From"]    = GMAIL_USER
            msg["To"]      = recipient
            msg["Subject"] = "Сириус — тревога"
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ctx, timeout=15) as smtp:
                smtp.login(GMAIL_USER, GMAIL_PASS)
                smtp.sendmail(GMAIL_USER, recipient, msg.as_string())
            log.info(f"SMS отправлено -> {recipient}")
        except Exception as e:
            log.error(f"Ошибка SMS -> {recipient}: {e}")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/notify":
            self.send_error(404); return
        if self.headers.get("X-Token", "") != SECRET_TOKEN:
            self.send_error(403); return
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length))
            text = body.get("text", "")
        except Exception:
            self.send_error(400); return

        # Игнорируем healthcheck-запросы от watchdog
        if text.strip().lower() == "healthcheck":
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")
            return

        send_email_sms(text)
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, fmt, *args):
        log.info(f"{self.address_string()} {fmt % args}")


if __name__ == "__main__":
    log.info(f"Notify server запущен на {LISTEN_HOST}:{LISTEN_PORT}")
    HTTPServer((LISTEN_HOST, LISTEN_PORT), Handler).serve_forever()
