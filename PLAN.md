# Контекст

Проект представляет собой backend системы, выполняющей функции обеспечения безопасности и мониторинга. Система позволяет обеспечить доступ к месту работы по FaceID, измерять время нахождения сотрудника на территории организации, проводить мониторинг времени активной работы и отдыха.

## Технологический стек

* **Язык программирования:** Python 3.12
* **Веб-фреймворк:** FastAPI
* **СУБД:** PostgreSQL 16 с расширением pgvector
* **ORM и работа с БД:** SQLAlchemy 2.0 (asyncio, asyncpg)
* **Миграции БД:** Alembic
* **Валидация и сериализация:** Pydantic v2 & pydantic-settings
* **Тестирование:** pytest, pytest-asyncio

## Планируемая архитектура проекта

```text
acms-backend/
├── alembic/                  # Миграции базы данных (asyncpg + pgvector)
│   ├── versions/             # Файлы миграций
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/
│   │   ├── dependencies.py   # Инъекции зависимостей (получение сессии БД, сервисы)
│   │   └── v1/
│   │       ├── endpoints/    # REST API эндпоинты (Этап 2)
│   │       │   ├── persons.py
│   │       │   ├── faces.py
│   │       │   ├── location_points.py
│   │       │   ├── records.py
│   │       │   └── sessions.py
│   │       └── router.py     # Сборка всех роутеров API v1
│   ├── core/
│   │   ├── config.py         # Настройки окружения (Pydantic BaseSettings)
│   │   └── database.py       # Инициализация AsyncEngine и AsyncSession
│   ├── crud/                 # Слой работы с БД
│   │   ├── base.py           # Базовый класс CRUDBase с поддержкой commit/flush
│   │   ├── person.py         # CRUD с фильтрацией по статусу и отделу
│   │   ├── face.py           # CRUD с векторным поиском схожих лиц через pgvector
│   │   ├── location_point.py # CRUD точек доступа/рабочих мест
│   │   ├── record.py         # CRUD журнала событий с фильтрацией по времени/лицу/точке
│   │   └── session.py        # CRUD рабочих сессий с поиском открытой сессии
│   ├── models/               # Модели SQLAlchemy (Mapped, DeclarativeBase)
│   │   ├── base.py           # Базовый класс моделей и Mixin
│   │   ├── enums.py          # Перечисления LocationType, SessionType
│   │   ├── person.py
│   │   ├── face.py
│   │   ├── location_point.py
│   │   ├── record.py
│   │   └── session.py
│   ├── schemas/              # Схемы Pydantic v2
│   │   ├── base.py
│   │   ├── person.py
│   │   ├── face.py
│   │   ├── location_point.py
│   │   ├── record.py
│   │   └── session.py
│   ├── services/             # Бизнес-логика (учет посещаемости)
│   │   └── attendance.py
│   └── main.py               # Точка входа FastAPI приложения
├── tests/                    # Автотесты (pytest + pytest-asyncio)
│   ├── conftest.py           # Фикстуры БД с транзакционным откатом (rollback)
│   ├── test_schemas/         # Модульные тесты схем Pydantic
│   ├── test_crud/            # Интеграционные тесты CRUD-слоя
│   ├── test_services/        # Тесты бизнес-логики сервисного слоя
│   └── test_api/             # Интеграционные тесты REST API (httpx AsyncClient)
├── docker-compose.yml        # PostgreSQL 16 + pgvector для локальной разработки и тестов
├── .env.example
├── alembic.ini
└── requirements.txt
```

---

# Этап 1 [ВЫПОЛНЕНО]: Реализовать базовый CRUD и слой данных

## 1. Согласованные архитектурные решения

1. **Объем работ этапа:**
   - Слой ядра и БД: `app/core/config.py`, `app/core/database.py`.
   - Модели SQLAlchemy 2.0: `app/models/`.
   - Схемы Pydantic v2: `app/schemas/`.
   - CRUD-слой: `app/crud/base.py` и специализированные CRUD-классы в `app/crud/`.
   - Окружение: `docker-compose.yml` (PostgreSQL 16 + pgvector), `.env.example`, `requirements.txt`.
   - Миграции Alembic: инициализация и первичная миграция с активацией расширения `vector`.
   - Автотесты: набор тестов валидации схем и интеграционных тестов CRUD с транзакционной изоляцией.
   - *REST API эндпоинты (`app/api/`)* вынесены в следующий этап.

2. **Биометрия и векторное хранилище:**
   - Использовать `pgvector` с размерностью 512 (`Vector(512)`).
   - Индекс HNSW для ускоренного косинусного поиска ближайших векторов лиц (`vector_cosine_ops`).
   - Метод `CRUDFace.search_by_embedding` для поиска похожих лиц по порогу сходства (cosine distance).

3. **Схема именования и поля:**
   - Поле `in` переименовано в `is_entry` (тип `bool`) во всех слоях (БД, модели, Pydantic) во избежание конфликтов с ключевыми словами SQL/Python.
   - Все временные метки используют `DateTime(timezone=True)` (TIMESTAMPTZ в Postgres, UTC).
   - Поле `Session.end_time` является nullable (`None`), что соответствует активной текущей сессии.

4. **Целостность данных и Foreign Keys (Audit-Safe стратегия):**
   - `Person` -> `Face`: `ON DELETE CASCADE` (при удалении человека удаляются его векторы лиц).
   - `Person` -> `Session`: `ON DELETE CASCADE` (при удалении человека удаляются его сессии).
   - `Person` -> `Record`: `ON DELETE SET NULL` (журнал проходов неприкосновенен для аудита безопасности; при удалении сотрудника запись события сохраняется с `person_id = NULL`).
   - `Location` -> `Record`: `ON DELETE RESTRICT` (точку прохода невозможно удалить, пока по ней есть события в журнале).

5. **Управление транзакциями в CRUDBase:**
   - Методы `create`, `update`, `remove` принимают параметр `commit: bool = True`.
   - По умолчанию выполняется `db.commit()` и `db.refresh()`.
   - При `commit=False` выполняется `db.flush()`, позволяя объединять действия в единую атомарную транзакцию сервисного слоя.

6. **Специализированные методы CRUD:**
   - `PersonCRUD`: фильтрация по `is_active` (`get_multi_by_status`), поиск по подразделению (`get_by_department`).
   - `FaceCRUD`: выборка лиц сотрудника (`get_by_person_id`), векторный поиск (`search_by_embedding`).
   - `LocationPointCRUD`: фильтрация по типу локации (`get_by_type`).
   - `RecordCRUD`: выборка по сотруднику, точке, временному диапазону (`get_by_time_range`), направлению `is_entry`.
   - `SessionCRUD`: получение активной сессии (`get_active_session` с условием `end_time IS NULL`), выборка сессий по дате (`get_by_work_date`).

7. **Стратегия тестирования:**
   - Тесты схем: проверка валидации, значений по умолчанию, сериализации.
   - Тесты CRUD: использование `pytest-asyncio` с транзакционным откатом (rollback) на каждую тестовую сессию для чистоты базы данных.

---

## 2. Спецификация схемы БД

### Перечисления
* `LocationType`: `ENTRY`, `WORKSTATION`
* `SessionType`: `WORK`, `REST`

### Таблицы и поля

#### `person`
* `id`: `BigInteger`, Primary Key, autoincrement
* `full_name`: `String(255)`, nullable=False
* `department`: `String(255)`, nullable=True
* `is_active`: `Boolean`, nullable=False, default=True, index=True

#### `face`
* `id`: `BigInteger`, Primary Key, autoincrement
* `person_id`: `BigInteger`, ForeignKey('person.id', ondelete='CASCADE'), nullable=False, index=True
* `embedding`: `Vector(512)`, nullable=False
* `created_at`: `DateTime(timezone=True)`, server_default=func.now(), nullable=False

#### `location_point`
* `id`: `Integer`, Primary Key, autoincrement
* `name`: `String(255)`, nullable=False, unique=True
* `type`: `Enum(LocationType, name="location_type")`, nullable=False, index=True

#### `record`
* `id`: `BigInteger`, Primary Key, autoincrement
* `person_id`: `BigInteger`, ForeignKey('person.id', ondelete='SET NULL'), nullable=True, index=True
* `location_id`: `Integer`, ForeignKey('location_point.id', ondelete='RESTRICT'), nullable=False, index=True
* `timestamp`: `DateTime(timezone=True)`, server_default=func.now(), nullable=False, index=True
* `is_entry`: `Boolean`, nullable=False
* `confidence_score`: `Float`, nullable=True
* `access_granted`: `Boolean`, nullable=False

#### `session`
* `id`: `BigInteger`, Primary Key, autoincrement
* `person_id`: `BigInteger`, ForeignKey('person.id', ondelete='CASCADE'), nullable=False, index=True
* `work_date`: `Date`, nullable=False, index=True
* `type`: `Enum(SessionType, name="session_type")`, nullable=False
* `start_time`: `DateTime(timezone=True)`, nullable=False
* `end_time`: `DateTime(timezone=True)`, nullable=True
* *Индекс:* частичный индекс `(person_id) WHERE end_time IS NULL` для мгновенного поиска активной сессии.

---

## 3. План реализации этапа

1. **[ВЫПОЛНЕНО] Инфраструктура и зависимости:**
   - Создать `requirements.txt` (fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, pgvector, pydantic, pydantic-settings, alembic, pytest, pytest-asyncio).
   - Создать `docker-compose.yml` с образом `pgvector/pgvector:pg16` и тестовой БД.
   - Создать `.env.example` и `.gitignore`.
2. **[ВЫПОЛНЕНО] Ядро приложения:**
   - `app/core/config.py`: настройки через `BaseSettings`.
   - `app/core/database.py`: создание `create_async_engine` и `async_sessionmaker`.
3. **[ВЫПОЛНЕНО] Модели данных (`app/models/`):**
   - Базовая модель `base.py` с `DeclarativeBase` и `AsyncAttrs`.
   - Модели перечислений `enums.py` (`LocationType`, `SessionType`).
   - Модели `person.py`, `face.py`, `location_point.py`, `record.py`, `session.py` с индексами и связями.
4. **[ВЫПОЛНЕНО] Базовый фундамент (CRUD, миграции и инфраструктура тестов):**
   - Базовые схемы: `app/schemas/base.py` (Pydantic v2 конфигурация с `from_attributes=True`).
   - Базовый CRUD: `app/crud/base.py` (универсальный класс `CRUDBase[ModelType, CreateSchemaType, UpdateSchemaType]` с асинхронными методами `get`, `get_multi`, `create`, `update`, `remove` и поддержкой `commit: bool = True`).
   - Миграции Alembic: настройка `alembic/env.py` (подключение `asyncpg`, `Base.metadata`, регистрация расширения `vector`), создание и проверка первичной миграции БД.
   - Инфраструктура тестов: `tests/conftest.py` с фикстурами тестового асинхронного движка, сессии с транзакционным откатом (`savepoint/rollback`).
5. **[ВЫПОЛНЕНО] Вертикальный срез: Person (Сотрудники):**
   - Схемы: `app/schemas/person.py` (`PersonBase`, `PersonCreate`, `PersonUpdate`, `PersonResponse`).
   - CRUD: `app/crud/person.py` (`CRUDPerson` с методами `get_multi_by_status`, `get_by_department`).
   - Тесты: модульные тесты схем + интеграционные CRUD-тесты для `Person`.
6. **[ВЫПОЛНЕНО] Вертикальный срез: Face (Биометрия и FaceID):**
   - Схемы: `app/schemas/face.py` (`FaceBase`, `FaceCreate`, `FaceUpdate`, `FaceResponse` с валидацией размерности вектора 512).
   - CRUD: `app/crud/face.py` (`CRUDFace` с методами `get_by_person_id` и векторным поиском `search_by_embedding` на базе косинусного расстояния pgvector).
   - Тесты: валидация эмбеддингов + интеграционные CRUD-тесты и тесты поиска похожих лиц.
7. **[ВЫПОЛНЕНО] Вертикальный срез: LocationPoint (Точки доступа и рабочие места):**
   - Схемы: `app/schemas/location_point.py` (`LocationPointBase`, `LocationPointCreate`, `LocationPointUpdate`, `LocationPointResponse`).
   - CRUD: `app/crud/location_point.py` (`CRUDLocationPoint` с фильтрацией `get_by_type`).
   - Тесты: модульные тесты схем + интеграционные CRUD-тесты для `LocationPoint`.
8. **[ВЫПОЛНЕНО] Вертикальный срез: Record (Журнал проходов и событий):**
   - Схемы: `app/schemas/record.py` (`RecordBase`, `RecordCreate`, `RecordUpdate`, `RecordResponse`).
   - CRUD: `app/crud/record.py` (`CRUDRecord` с выборками по диапазону времени `get_by_time_range`, сотруднику, локации, направлению).
   - Тесты: модульные тесты схем + интеграционные CRUD-тесты с проверкой поведения внешних ключей `ON DELETE SET NULL` и `RESTRICT`.
9. **[ВЫПОЛНЕНО] Вертикальный срез: Session (Рабочие сессии и тайм-трекинг):**
   - Схемы: `app/schemas/session.py` (`SessionBase`, `SessionCreate`, `SessionUpdate`, `SessionResponse`).
   - CRUD: `app/crud/session.py` (`CRUDSession` с методами `get_active_session` и `get_sessions_by_date`).
   - Тесты: модульные тесты схем + интеграционные CRUD-тесты управления жизненным циклом сессий (открытие, закрытие, активный статус).

---

# Этап 2 [ВЫПОЛНЕНО]: Сервисный слой бизнес-логики и REST API эндпоинты

## 1. Согласованные архитектурные решения (Этап 2)

1. **Авторизация и конфигурация (MVP):**
   - На этапе MVP все эндпоинты открытые (без JWT/API-ключей; `app/core/security.py` вынесен за рамки текущего этапа).
   - Все вычисления времени, `work_date` и аналитики выполняются в **UTC** (`DateTime(timezone=True)`).

2. **Разделение распознавания лиц и регистрации проходов:**
   - Распознавание лица выполняется в `POST /api/v1/faces/recognize` (`{embedding, limit=1, threshold=None}` $\rightarrow$ список кандидатов `[{face_id, person_id, full_name, department, is_active, distance, confidence_score}]`, где `confidence_score = max(0.0, 1.0 - distance)`).
   - Порог уверенности и принятие решения об `access_granted` остаются на стороне front-end (сервер не хранит глобальный `FACE_DISTANCE_THRESHOLD`).
   - Клиент передаёт результат прохода в `POST /api/v1/records/` (`RecordCreate`), который вызывает `AttendanceService.process_record`.

3. **Бизнес-логика `AttendanceService` (`app/services/attendance.py`):**
   - Атомарная транзакция (`commit=False` на уровне CRUD, единый `db.commit()`).
   - Проверка существования `location_point` и (если задан) `person` (`404`, если не найдены).
   - Защита неактивных сотрудников: если `person.is_active == False`, сервер принудительно выставляет `access_granted = False` (пишет отказ в `Record` и не изменяет `Session`).
   - **Машина состояний сессий** (при `access_granted=True` и `person_id != None`):
     - `ENTRY` + `is_entry=True` $\rightarrow$ открывает `REST`.
     - `WORKSTATION` + `is_entry=True` $\rightarrow$ переводит в `WORK` (закрывает `REST`).
     - `WORKSTATION` + `is_entry=False` $\rightarrow$ переводит в `REST` (закрывает `WORK`).
     - `ENTRY` + `is_entry=False` $\rightarrow$ закрывает любую активную сессию (`WORK` или `REST`).
   - **Идемпотентность и обработка аномалий:**
     - Повторный скан того же целевого типа (`WORK` при уже активной `WORK` и т.д.) сохраняет текущую активную сессию.
     - Просроченная активная сессия за прошлую дату (`active_session.work_date != ts.date()`) автоматически закрывается с `end_time = ts`, после чего выполняется целевое действие текущего прохода.
     - Выход без активной сессии не вызывает ошибки — фиксируется только `Record`.
   - **Аналитика и ручное управление сессиями:**
     - `get_person_summary(db, person_id, start_date, end_date)` — расчёт `work_seconds`, `rest_seconds`, `total_presence_seconds` (с учётом текущей активной сессии в границах интервала) и `current_status` (`WORK` / `REST` / `OUTSIDE`).
     - `close_session(db, session_id, end_time=None)` — ручное закрытие зависшей активной сессии (`end_time` по умолчанию `now(UTC)`).

4. **Контракты и целостность REST API (`/api/v1`):**
   - `persons.py` (`/persons`): `GET /`, `POST /`, `GET /{person_id}`, `PATCH /{person_id}`, `DELETE /{person_id}` (hard delete со срабатыванием Audit-Safe FK).
   - `faces.py` (`/faces`): `POST /`, `GET /person/{person_id}`, `GET /{face_id}`, `DELETE /{face_id}`, `POST /recognize`.
   - `location_points.py` (`/location-points`): `GET /`, `POST /` (`409` при дубликате имени), `GET /{location_id}`, `PATCH /{location_id}` (`409` при дубликате), `DELETE /{location_id}` (`409 Conflict` при наличии связанных `Record` из-за `ON DELETE RESTRICT`).
   - `records.py` (`/records`): `POST /` (через `AttendanceService.process_record`), `GET /` (фильтры по времени, `person_id`, `location_id`, `is_entry`, `access_granted`), `GET /{record_id}` (журнал неизменяем — без `PATCH`/`DELETE`).
   - `sessions.py` (`/sessions`): `GET /` (фильтры по `work_date`, `person_id`, `session_type`), `GET /active/{person_id}`, `GET /summary/{person_id}`, `POST /{session_id}/close`, `GET /{session_id}`.

5. **Стратегия тестирования (TDD):**
   - Перед реализацией каждого шага пишутся тесты (`tests/test_services/`, `tests/test_api/`).
   - API-тесты используют `httpx.AsyncClient` + `ASGITransport` с подменой зависимости `get_async_session` на тестовую транзакционную `async_session`.

---

## 2. План реализации Этапа 2

1. **[ВЫПОЛНЕНО] Сервис бизнес-логики (`AttendanceService`):**
   - Добавить доменные исключения и сервис `app/services/attendance.py` (`process_record`, `close_session`, `get_person_summary`).
   - Добавить схемы ответа аналитики и ручного закрытия в `app/schemas/session.py` (`SessionCloseRequest`, `AttendanceSummaryResponse`).
   - Написать тесты в `tests/test_services/test_attendance_service.py` (сначала Red, затем реализация и Green).
2. **[ВЫПОЛНЕНО] Каркас FastAPI и зависимости (`app/api/`, `app/main.py`):**
   - Создать `app/api/dependencies.py` (`get_db`, `get_attendance_service`).
   - Создать `app/api/v1/router.py` и `app/main.py` (CORS middleware, `GET /health`, подключение `/api/v1`).
   - Расширить `tests/conftest.py` фикстурой `async_client` (`httpx.AsyncClient`) с override `get_async_session`.
3. **[ВЫПОЛНЕНО] Эндпоинты API: Persons (`app/api/v1/endpoints/persons.py`):**
   - Тесты `tests/test_api/test_persons_api.py` (CRUD, фильтры по `is_active`/`department`, `404`, hard delete с проверкой каскада и `Record.person_id = NULL`).
   - Реализация роутера `/api/v1/persons`.
4. **[ВЫПОЛНЕНО] Эндпоинты API: Faces (`app/api/v1/endpoints/faces.py`):**
   - Добавить схемы распознавания в `app/schemas/face.py` (`FaceRecognizeRequest`, `FaceRecognizeMatch`).
   - Тесты `tests/test_api/test_faces_api.py` (CRUD эмбеддингов, `404` при несуществующем сотруднике, `POST /recognize` с ранжированием, `confidence_score`, `is_active`, пустой базой и `422` при неверной размерности).
   - Реализация роутера `/api/v1/faces`.
5. **[ВЫПОЛНЕНО] Эндпоинты API: LocationPoints (`app/api/v1/endpoints/location_points.py`):**
   - Тесты `tests/test_api/test_location_points_api.py` (CRUD, фильтр по типу, `409 Conflict` при дубликате имени и при удалении точки с привязанными `Record`).
   - Реализация роутера `/api/v1/location-points`.
6. **[ВЫПОЛНЕНО] Эндпоинты API: Records (`app/api/v1/endpoints/records.py`):**
   - Тесты `tests/test_api/test_records_api.py` (`POST /` запускает переходы сессий через `AttendanceService`, принудительный отказ для неактивного сотрудника, `404` для несуществующих `person`/`location`, фильтрация `GET /`, отсутствие `PATCH`/`DELETE`).
   - Реализация роутера `/api/v1/records`.
7. **[ВЫПОЛНЕНО] Эндпоинты API: Sessions (`app/api/v1/endpoints/sessions.py`):**
   - Тесты `tests/test_api/test_sessions_api.py` (список с фильтрами, `GET /active/{person_id}`, `GET /summary/{person_id}` за день и диапазон, `POST /{session_id}/close`, граничные ошибки `400`/`404`/`409`).
   - Реализация роутера `/api/v1/sessions` и финальный прогон всего набора тестов.
