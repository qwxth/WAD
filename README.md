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

Адрес публикации отдельного фронтенда — [qwxth/loadforecast-frontend](https://github.com/qwxth/loadforecast-frontend). Ветки `lab5-react-spa`, `codex/lab6-react-api` и `codex/lab7-pwa` соответствуют версиям на mock, с API и в режиме PWA/HTTPS. В каждой версии README описывает запуск и интерфейс.

## Материалы для защиты

- [Файл исправлений](output/Исправления_Андреев_ИУ5-53Б.docx), [ЛР‑3 Postman](output/ЛР3.postman_collection.json) и [ЛР‑4 Postman](output/ЛР4.postman_collection.json). В учебной коллекции ЛР‑3 десять запросов — 4 GET, 4 POST, 1 PUT и 1 DELETE.
- [Отчёт ЛР‑5](output/ЛР5_Андреев_ИУ5-53Б.docx) с девятью рисунками и отдельной страницей расчёта. [Исходные вычисления](HARDWARE_CALC_LAB5.md).
- [ТЗ и РПЗ](ТЗ_и_РПЗ_Андреев_ИУ5-53Б.docx), [исходник схем StarUML](screen/corrected_staruml/Andreev_LoadPatterns.mdj) и [лист А3](output/pdf/А3_Код_ленты_Андреев.pdf).
