# ============================================================
# Конфигурация проекта Sirius Monitor
# ============================================================

# Сириус (Болид)
SIRIUS_HOST = "http://192.168.127.254"
USERNAME = "admin"
PASSWORD = "11111"
POLL_INTERVAL = 3  # секунд между опросами

# Email-уведомления (через локальный notify-сервер на мини-ПК)
SMS_NOTIFY_URL   = "http://127.0.0.1:8181/notify"
SMS_NOTIFY_TOKEN = "Sirius2026sms"

# Настройки почты (Mail.ru SMTP)
SMTP_HOST     = "smtp.mail.ru"
SMTP_PORT     = 465
GMAIL_USER    = "a_sirius@internet.ru"
# GMAIL_PASS вынесен в .env — создайте .env файл с GMAIL_PASS=<ваш_пароль>
SMS_RECIPIENTS = ["a_sirius@internet.ru"]
