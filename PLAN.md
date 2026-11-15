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
│   │   ├── dependencies.py   # Инъекции зависимостей (получение сессии БД, проверка токенов)
│   │   └── v1/
│   │       ├── endpoints/    # REST API эндпоинты (следующий этап)
│   │       │   ├── employees.py
│   │       │   ├── biometrics.py
│   │       │   ├── location_points.py
│   │       │   ├── records.py
│   │       │   └── sessions.py
│   │       └── router.py     # Сборка всех роутеров API v1
│   ├── core/
│   │   ├── config.py         # Настройки окружения (Pydantic BaseSettings)
│   │   ├── database.py       # Инициализация AsyncEngine и AsyncSession
│   │   └── security.py       # API-ключи для камер/терминалов, JWT для админов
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
│   └── test_crud/            # Интеграционные тесты CRUD-слоя
├── docker-compose.yml        # PostgreSQL 16 + pgvector для локальной разработки и тестов
├── .env.example
├── alembic.ini
└── requirements.txt
```

---

# Текущая задача: Реализовать базовый CRUD и слой данных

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

1. **Инфраструктура и зависимости:**
   - Создать `requirements.txt` (fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, pgvector, pydantic, pydantic-settings, alembic, pytest, pytest-asyncio).
   - Создать `docker-compose.yml` с образом `pgvector/pgvector:pg16` и тестовой БД.
   - Создать `.env.example`.
2. **Ядро приложения:**
   - `app/core/config.py`: настройки через `BaseSettings`.
   - `app/core/database.py`: создание `create_async_engine` и `async_sessionmaker`.
3. **Модели данных (`app/models/`):**
   - Базовая модель `base.py` с `DeclarativeBase`.
   - Модели перечислений `enums.py`.
   - Модели `person.py`, `face.py`, `location_point.py`, `record.py`, `session.py` со связями `relationship`.
4. **Схемы данных (`app/schemas/`):**
   - Pydantic v2 схемы с разделением `Base`, `Create`, `Update`, `Response` для всех сущностей.
5. **CRUD-слой (`app/crud/`):**
   - Базовый `CRUDBase` с дженериками `[ModelType, CreateSchemaType, UpdateSchemaType]`.
   - Специфичные классы `CRUDPerson`, `CRUDFace`, `CRUDLocationPoint`, `CRUDRecord`, `CRUDSession`.
6. **Миграции Alembic:**
   - Инициализация асинхронного `alembic/env.py`.
   - Создание миграции: `CREATE EXTENSION IF NOT EXISTS vector;` и создание таблиц с индексами.
7. **Тестирование (`tests/`):**
   - Настройка фикстур `conftest.py`.
   - Модульные тесты валидации схем.
   - Тесты операций CRUD и доменных методов.
