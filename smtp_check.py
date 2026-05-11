import smtplib, ssl

host = "smtp.mail.ru"
port = 465
user = "a_sirius@internet.ru"
password = "Jg86fZwqPWfayxno9WTM"

try:
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL(host, port, context=ctx, timeout=10) as smtp:
        smtp.login(user, password)
        print("SMTP OK - авторизация успешна")
except Exception as e:
    print(f"SMTP FAIL: {e}")
