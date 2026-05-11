# Контекст проекта — Мониторинг Сириус (Болид) v2

## API Сириуса (подтверждено из живых данных)

### Авторизация
1. Session ID: `md5(random())[:-1]` → 31 символ
2. `POST /login` body: `{"user":"admin","password":"12345","session":"<id>"}`
3. Все запросы: `?session=<id>`
4. При 401 — переавторизация

### Эндпоинты
- `GET /events/info?session=<id>` — метаданные
- `GET /events/last_index?session=<id>` — последний индекс
- `GET /events/read/{idx}/{cnt}?session=<id>` — события (ПРАВИЛЬНЫЙ URL!)

### Карта state_class (ПОДТВЕРЖДЕНО)
| state_class | Событие | Тревога |
|---|---|---|
| 1 | 🔥 Пожар / Пожар 2 | ДА |
| 4 | ⚠️ Неисправность канала связи | ДА |
| 8 | ✅ Восстановление канала связи | нет |
| 10 | ℹ️ Прочее (идентификация, выходы) | нет |
| 0 | ✅ ИУ в рабочем состоянии | нет |

### Пример события
```json
{"time":"11.04.2026 19:00:12","event":"Пожар 2","element":"ВТМ 1","zone":"(5) Пом. Тамбур 2эт.","state_class":1,"alarm":true,"index":6256}
```

## Архитектура
```
[Сириус] --Ethernet--> [Мини-ПК Win10 + WireGuard]
                              |
                        VPN туннель
                              |
                           [VPS Ubuntu]
                         /      |       \
                   Nginx     Monitor    LLM CLI
                 (reverse   (monitor    (Claude
                  proxy)     .py)        Code)
                                |
                           Telegram Bot
```

## Текущий статус
- ✅ API исследован
- ✅ Коды событий подтверждены
- ✅ sirius_monitor_v2.py готов
- ⬜ Тест на мини-ПК
- ⬜ WireGuard туннель
- ⬜ Telegram бот
- ⬜ Nginx reverse proxy
- ⬜ LLM CLI агент
