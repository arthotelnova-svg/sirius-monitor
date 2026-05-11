# Sirius Secrets Handling

Этот файл намеренно не содержит паролей.

## Где находятся секреты

- nginx Basic Auth hash: `/etc/nginx/.htpasswd` на VPS.
- Пароль Сириуса: `config.py` на mini-PC.
- Notify token: `config.py` на mini-PC и relay config на VPS.
- SSH key для reverse tunnel: на mini-PC, используется `ssh_tunnel.py`.

## Правило передачи

Пароли передавать заказчику отдельным защищённым каналом, не хранить в Markdown-документации и issue-трекерах.

## Ротация

См. `OPERATIONS.md`:

- раздел “Изменение внешнего nginx пароля”;
- раздел “Изменение пароля Сириуса”.
