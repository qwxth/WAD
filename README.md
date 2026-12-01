# LoadForecast — сервер прогноза нагрузки

Герман Андреев, ИУ5-53Б. FastAPI обслуживает ленту, фильтрацию, публикацию и отметки «Нравится». PostgreSQL хранит пользователей и паттерны, Redis — сессии, MinIO — изображения и видео.

## Запуск API

```sh
docker compose up -d postgres redis minio
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/alembic upgrade head
venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
```

Контракт доступен по адресу `http://127.0.0.1:8000/openapi.json`. Для отдельного учебного окружения можно задать `DATABASE_URL`, `REDIS_URL`, `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` и `MINIO_PUBLIC_URL`. Демонстрационные данные из `init_data.py` предназначены для отдельной пустой базы. Создать собственную учётную запись можно на странице «Вход» фронтенда.

При обновлении старой схемы Alembic добавляет `published_at` и запрещает пустой `password_hash`. Даты старых публикаций остаются неизвестными, а прежние учётные записи без пароля получают служебное значение, запрещающее вход. Lua в [api/session_get_and_extend.lua](api/session_get_and_extend.lua) атомарно читает `user_id` и продлевает TTL сессии.

## Отдельный фронтенд

Адрес отдельного фронтенда — [qwxth/loadforecast-frontend](https://github.com/qwxth/loadforecast-frontend). Ветки `lab5-react-spa`, `lab6-react-api` и `lab7-pwa` соответствуют версиям на mock, с API и в режиме PWA/HTTPS. В каждой версии README описывает запуск и интерфейс. Демоверсия ЛР‑7 опубликована на [GitHub Pages](https://qwxth.github.io/loadforecast-frontend/).

## Материалы для защиты

- [Файл исправлений](output/Исправления_Андреев_ИУ5-53Б.docx), [ЛР‑3 Postman](output/ЛР3.postman_collection.json) и [ЛР‑4 Postman](output/ЛР4.postman_collection.json). В учебной коллекции ЛР‑3 десять запросов — 4 GET, 4 POST, 1 PUT и 1 DELETE.
- [Отчёт ЛР‑5](output/ЛР5_Андреев_ИУ5-53Б.docx) с девятью рисунками и отдельной страницей расчёта. [Исходные вычисления](HARDWARE_CALC_LAB5.md).
- [Отчёт ЛР‑6](output/ЛР6_Андреев_ИУ5-53Б.docx) и [отчёт ЛР‑7](output/ЛР7_Андреев_ИУ5-53Б.docx).
- [ТЗ и РПЗ](ТЗ_и_РПЗ_Андреев_ИУ5-53Б.docx), [исходник схем StarUML](screen/corrected_staruml/Andreev_LoadPatterns.mdj) и [лист А3](output/pdf/А3_Код_ленты_Андреев.pdf).

## РК. Дополнительные атрибуты паттернов

После `venv/bin/alembic upgrade head` в PostgreSQL доступны справочник `pattern_attributes` и таблица значений `pattern_attribute_values`. Составной ключ `(pattern_id, attribute_id)` позволяет сохранить одно значение атрибута для паттерна. `GET /api/load_patterns/{id}/attributes` возвращает все определения с `value: null`, если значение пустое. Владелец меняет значения через `PATCH /api/load_patterns/{id}/attributes` или страницу «Редактировать атрибуты».

Для показа на учебной базе подставьте ID одного опубликованного паттерна вместо `1` и выполните в Adminer:

```sql
WITH attribute AS (
    INSERT INTO pattern_attributes (name)
    VALUES ('Источник трафика')
    RETURNING id
)
INSERT INTO pattern_attribute_values (pattern_id, attribute_id, value)
SELECT 1, id, 'Реверс-прокси' FROM attribute;
```

После обновления первой карточки видно значение, в другой карточке видно то же имя с пустым значением. Переименование в справочнике отображается на обеих карточках:

```sql
UPDATE pattern_attributes
SET name = 'Канал трафика'
WHERE name = 'Источник трафика';
```
