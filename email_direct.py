import smtplib, ssl
from email.mime.text import MIMEText

host = "smtp.mail.ru"
port = 465
user = "a_sirius@internet.ru"
password = "Jg86fZwqPWfayxno9WTM"
to = "a_sirius@internet.ru"

text = """🔥 Тестовое уведомление от Sirius Monitor

Это проверка работы email-уведомлений.
Если ты получил это письмо — всё работает корректно."""

msg = MIMEText(text, "plain", "utf-8")
msg["From"] = user
msg["To"] = to
msg["Subject"] = "Сириус — тревога"

try:
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL(host, port, context=ctx, timeout=15) as smtp:
        smtp.login(user, password)
        smtp.sendmail(user, to, msg.as_string())
        print("EMAIL SENT OK")
except Exception as e:
    print(f"EMAIL FAIL: {e}")
