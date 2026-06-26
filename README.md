# Тайный Санта — Backend

Backend приложения для жеребьёвки «Тайный Санта». Пользователи создают события, добавляют вишлисты, участвуют в жеребьёвке.

## Стек

- **Python 3.11** + **FastAPI**
- **SQLAlchemy 2.0** (async) + **PostgreSQL** + **psycopg[binary]**
- **Redis** (OTP, blacklist токенов)
- **PyJWT** + **bcrypt** (аутентификация)
- **Pydantic v2** (валидация)
- **httpx** (межсервисное взаимодействие)

## Архитектура

```
.
├── main.py                 # Единый запуск всех микросервисов
├── shared/                 # Общий код для всех сервисов
│   └── security.py         # JWT, bcrypt, token decode
├── user_service/           # Сервис пользователей (порт 8001)
│   ├── config.py           # Pydantic Settings
│   ├── database.py         # Async engine + session
│   ├── cache.py            # Redis репозиторий (OTP, blacklist)
│   ├── dependencies.py     # DI (get_current_user, require_admin)
│   ├── endpoints.py        # API эндпоинты
│   ├── main.py             # FastAPI app + lifespan
│   ├── models.py           # SQLAlchemy модели
│   ├── repo.py             # Слой доступа к БД
│   ├── schemas.py          # Pydantic схемы
│   └── service.py          # Бизнес-логика
├── wishlist_service/       # Сервис вишлистов (порт 8002)
│   ├── config.py
│   ├── database.py
│   ├── dependencies.py
│   ├── endpoints.py
│   ├── main.py
│   ├── models.py
│   ├── repo.py
│   ├── schemas.py
│   └── service.py
└── event_service/          # Сервис событий (порт 8003)
    ├── config.py
    ├── database.py
    ├── dependencies.py
    ├── endpoints.py
    ├── main.py
    ├── models.py
    ├── repo.py
    ├── schemas.py
    └── service.py
```

### Паттерн

```
endpoint → service → repository → model
               ↕
            schema (валидация)
```

Чистое разделение слоёв: endpoint не содержит бизнес-логики, repository не знает про HTTP, service содержит всю бизнес-логику.

### Микросервисы

| Сервис | Порт | БД | Ответственность |
|--------|------|-----|-----------------|
| User Service | 8001 | `db_user` | Регистрация, аутентификация, роли, OTP |
| Wishlist Service | 8002 | `db_wishlists` | Вишлисты, айтемы, главный вишлист |
| Event Service | 8003 | `db_events` | События, участники, жеребьёвка, подарки |

### Межсервисное взаимодействие

- **Events → Wishlists**: при присоединении к событию с `wishlist_id` — проверка владения через HTTP
- **Все сервисы → shared**: единый `security.py` для JWT/bcrypt

## База данных (db-per-service)

Три отдельные БД на одном PostgreSQL (порты 5432/5433/5434/5435):

| БД | Сервис | Таблицы |
|---|---|---|
| `db_user` | User Service | `users`, `user_roles` |
| `db_wishlists` | Wishlist Service | `wishlists`, `items` |
| `db_events` | Event Service | `events`, `event_participants` |

## Запуск
## Запуск

### Вариант 1: Docker (рекомендуемый)

Требуется только **Docker** и **Docker Compose** — ничего устанавливать не нужно.

```bash
# Клонируйте репозиторий
git clone https://github.com/RomanKastusik/secret_santa.git
cd secret_santa

# Запустите всё (PostgreSQL + Redis + приложение)
docker compose up --build
```

Первый запуск создаст все необходимые базы данных (`db_user`, `db_wishlists`, `db_events`) автоматически.

Swagger доступен после запуска:
- User Service: `http://localhost:8001/docs`
- Wishlist Service: `http://localhost:8002/docs`
- Events Service: `http://localhost:8003/docs`

Остановка: `Ctrl+C` или `docker compose down`

### Вариант 2: Локальный (без Docker)

Требуется **Python 3.11+**, **PostgreSQL** (локальный), **Redis** (локальный).

#### 1. Инфраструктура

PostgreSQL локально. Создайте базы:
```sql
CREATE DATABASE db_user;
CREATE DATABASE db_wishlists;
CREATE DATABASE db_events;
```

#### 2. Переменные окружения (.env)

```env
DATABASE_URL=postgresql+asyncpg://santa_admin:santa_secret_2026@localhost:5432/db_user
DATABASE_WISHLISTS_URL=postgresql+asyncpg://santa_admin:santa_secret_2026@localhost:5432/db_wishlists
DATABASE_EVENTS_URL=postgresql+asyncpg://santa_admin:santa_secret_2026@localhost:5432/db_events
REDIS_URL=redis://:santa_redis_pass@localhost:6379/0
SECRET_KEY=db1866...c97e
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
SUPERADMIN_PHONE=+375****7304
SUPERADMIN_PASSWORD=admin123
```

#### 3. Установка зависимостей

```bash
cd <путь-к-проекту>
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

#### 4. Запуск

```bash
# Все сервисы одним процессом
python main.py

# Или по отдельности (для разработки)
uvicorn user_service.main:app --host 0.0.0.0 --port 8001 --reload
uvicorn wishlist_service.main:app --host 0.0.0.0 --port 8002 --reload
uvicorn event_service.main:app --host 0.0.0.0 --port 8003 --reload
```

Swagger доступен на каждом сервисе:
- User: `http://localhost:8001/docs`
- Wishlist: `http://localhost:8002/docs`
- Events: `http://localhost:8003/docs`

## API

### User Service (8001)

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/users/register` | Регистрация (phone + password) → отправка OTP (аккаунт без токенов) |
| POST | `/api/users/verify-otp` | Подтверждение OTP → access + refresh |
| POST | `/api/users/resend-otp` | Повторная отправка OTP (параметр: phone) |
| POST | `/api/users/request-otp` | Запрос OTP для смены пароля/телефона (auth required) |
| POST | `/api/users/login` | Логин (phone + password) → access + refresh |
| POST | `/api/users/refresh` | Обновление access токена (не нужен после новых правил) |
| POST | `/api/users/logout` | Выход (blacklist токенов) |
| GET | `/api/users/me` | Профиль текущего пользователя |
| PATCH | `/api/users/me` | Редактирование профиля |
| POST | `/api/users/change-password` | Смена пароля (требуется OTP) |
| POST | `/api/users/{user_id}/roles` | Добавить роль (только SUPERADMIN) |
| DELETE | `/api/users/{user_id}/roles/{role_name}` | Удалить роль (только SUPERADMIN) |

### Wishlist Service (8002)

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/wishlists` | Создать вишлист |
| GET | `/api/wishlists` | Все вишлисты пользователя |
| GET | `/api/wishlists/{id}` | Конкретный вишлист |
| PATCH | `/api/wishlists/{id}` | Обновить вишлист |
| DELETE | `/api/wishlists/{id}` | Удалить вишлист |
| POST | `/api/wishlists/{id}/items` | Добавить айтем |
| PATCH | `/api/wishlists/{id}/items/{item_id}` | Обновить айтем |
| DELETE | `/api/wishlists/{id}/items/{item_id}` | Удалить айтем |

### Event Service (8003)

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/events` | Создать событие |
| GET | `/api/events/active` | Активные события |
| GET | `/api/events/past` | Прошедшие события |
| GET | `/api/events/archived` | Архивные события |
| GET | `/api/events/{id}` | Конкретное событие |
| PATCH | `/api/events/{id}` | Обновить событие (только creator, статус created) |
| POST | `/api/events/{id}/start` | Запустить событие (≥2 участников) |
| POST | `/api/events/{id}/complete` | Завершить событие |
| POST | `/api/events/{id}/archive` | Архивировать событие |
| POST | `/api/events/{id}/participants` | Добавить участника (только creator) |
| POST | `/api/events/{id}/join` | Присоединиться к событию |
| DELETE | `/api/events/{id}/leave` | Покинуть событие |
| POST | `/api/events/{id}/draw` | Жеребьёвка (только creator) |
| GET | `/api/events/{id}/participants` | Список участников |
| GET | `/api/events/{id}/my-participation` | Моя запись участника |
| PATCH | `/api/events/{id}/gift-sent` | Отметить подарок отправленным |
| PATCH | `/api/events/{id}/gift-sent/cancel` | Отменить отметку подарка |

## Жизненный цикл события

## OTP Flow

Регистрация теперь **двухэтапная**:

```
1. POST /api/users/register  → { "message": "OTP отправлен..." }
2. POST /api/users/verify-otp  → { "access_token": "...", "refresh_token": "..." }
```

OTP-код логируется в stdout (для разработки):
```
INFO: OTP generated for phone ****7304 | code: 123456
INFO: OTP for action generated for phone ****7304 | code: 654321
```

Для чувствительных действий (смена пароля, смена телефона) — отдельный запрос OTP:
```
1. POST /api/users/request-otp  (auth) → генерирует и логирует OTP
2. POST /api/users/change-password  (auth + OTP) → подтверждает и применяет
```

```
CREATED ──start──→ ACTIVE ──complete──→ COMPLETED ──archive──→ ARCHIVED
   │                 │
   │                 └──draw──→ (назначаются получатели)
   │
   └── join/participants (другие присоединяются)
```

## Жеребьёвка

Алгоритм гарантирует **беспорядок (derangement)**: ни один Санта не дарит сам себе. Используется Fisher-Yates с финальной проверкой и swap при необходимости.

## Безопасность

- Пароли хэшируются bcrypt (rounds=12)
- Access/Refresh токены (PyJWT, HS256)
- OTP-код для входа/смены пароля (хранится в Redis, TTL 5 мин)
- Blacklist токенов при logout (Redis, TTL = время жизни токена)
- Валидация всех входных данных через Pydantic v2
- Пароль: минимум 6 символов, хотя бы 1 цифра + 1 буква
- Телефон: E.164 формат (+375XXXXXXXXX)
- Username: 3-50 символов, только буквы/цифры/подчёркивание

## Пользователи

| Телефон | Username | Роль | Пароль |
|---------|----------|------|--------|
| `+375****7304` | admin | SUPERADMIN | `admin123` |
| `+121****1212` | name | USER | *(задан при регистрации)* |
| `+123****3123` | 123123 | USER | *(задан при регистрации)* |
| `+375****4567` | testuser | USER | *(задан при регистрации)* |
| `+375****7333` | roman | USER | *(задан при регистрации)* |

> **Примечание:** пароли обычных пользователей хранятся в виде bcrypt-хэша — их невозможно прочитать из БД. Для входа используйте пароль заданный при регистрации, или зарегистрируйте нового пользователя.

---

## Суперадмин

По умолчанию:
- Телефон: `+375****7304`
- Пароль: `admin123`

Настраивается через `SUPERADMIN_PHONE` и `SUPERADMIN_PASSWORD` в `.env`.

### Создание суперадмина при первом запуске

Суперадмин **не создаётся автоматически**. Первый запущенный пользователь с телефоном из `SUPERADMIN_PHONE` должен быть создан вручную через SQL или через API:

```bash
# 1. Запустите сервисы
python main.py

# 2. Зарегистрируйте пользователя с телефоном суперадмина
curl -X POST http://localhost:8001/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"phone": "+375336567304", "password": "admin123"}'

# 3. Подтвердите OTP (посмотрите в логах или используйте OTP_CHEAT_CODE в .env)
curl -X POST http://localhost:8001/api/users/verify-otp \
  -H "Content-Type: application/json" \
  -d '{"phone": "+375336567304", "otp_code": "123456"}'

# 4. Назначьте роль SUPERADMIN
curl -X POST http://localhost:8001/api/users/{user_id}/roles \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <access_token>" \
  -d '{"role_name": "SUPERADMIN"}'
```

После этого можно логиниться как `+375336567304` / `admin123`.
