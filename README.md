# LoadForecast — прогноз нагрузки на сервер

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

На ноутбуке порт 5432 занят системным PostgreSQL. Для запуска WAD в первом терминале задайте другой входной порт контейнера и такое же значение в адресе базы. Затем запустите контейнеры, миграцию и FastAPI.

```sh
export LOADFORECAST_PG_PORT=55432
export DATABASE_URL=postgresql+psycopg://loadforecast:loadforecast123@127.0.0.1:55432/loadforecast_db
docker compose up -d postgres redis minio
venv/bin/alembic upgrade head
venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
```

Для показа по LAN во втором терминале откройте репозиторий фронтенда и выполните `npm run build:lan && npm run serve:lan`. В Safari откройте `https://192.168.1.17:8443`. На iPhone понадобится доверенный корневой сертификат стенда. Для показа API через HTTPS используйте [коллекцию ЛР‑7 LAN](output/ЛР7_LAN.postman_collection.json).

При обновлении старой схемы Alembic добавляет `published_at` и запрещает пустой `password_hash`. Даты старых публикаций остаются неизвестными, а прежние учётные записи без пароля получают служебное значение, запрещающее вход. Lua в [api/session_get_and_extend.lua](api/session_get_and_extend.lua) атомарно читает `user_id` и продлевает TTL сессии.

## Отдельный фронтенд

Адрес отдельного фронтенда — [qwxth/loadforecast-frontend](https://github.com/qwxth/loadforecast-frontend). Ветки `lab5-react-spa`, `lab6-react-api` и `lab7-pwa` соответствуют версиям на mock, с API и в режиме PWA/HTTPS. В каждой версии README описывает запуск и интерфейс. Демоверсия ЛР‑7 опубликована на [GitHub Pages](https://qwxth.github.io/loadforecast-frontend/).

## Материалы для защиты

- [Файл исправлений](output/Исправления_Андреев_ИУ5-53Б.docx), [ЛР‑3 Postman](output/ЛР3.postman_collection.json) и [ЛР‑4 Postman](output/ЛР4.postman_collection.json). В учебной коллекции ЛР‑3 10 методов — 3 GET, 5 POST, 1 PUT и 1 DELETE. Для первого и следующего паттерна отправьте «GET лента» с разными параметрами.
- [Отчёт ЛР‑5](output/ЛР5_Андреев_ИУ5-53Б.docx) с девятью рисунками и отдельной страницей расчёта. [Исходные вычисления](HARDWARE_CALC_LAB5.md).
- [Отчёт ЛР‑6](output/ЛР6_Андреев_ИУ5-53Б.docx) и [отчёт ЛР‑7](output/ЛР7_Андреев_ИУ5-53Б.docx).
- [Итоговая РПЗ ЛР‑8](РПЗ_Андреев_ИУ5-53Б.docx), [исходник схем StarUML](screen/corrected_staruml/Andreev_LoadPatterns.mdj) и два листа А3 — [код ленты](output/pdf/А3_Код_ленты_Андреев.pdf) и [развёртывание](output/pdf/А3_Развёртывание_Андреев.pdf).

В итоговой РПЗ описаны предметная область, архитектура, алгоритмы, расчёт аппаратных требований и интерфейс. Техническое задание входит в приложение А, контракт веб-сервиса — в приложение Б. [Скриншот размера файла](output/ЛР8_Размер_РПЗ.png).

## Лента и поля паттерна

Один метод `GET /api/load_patterns/feed` принимает три варианта запроса. Без параметров он возвращает первый опубликованный паттерн. Параметр `id` выбирает указанную запись, а `id` вместе с `next=true` — следующую. Фильтр плитки `max_expected` задаёт максимум матожидания в миллионах обращений.

По кнопке «Далее» требуется название. Фото и видео можно приложить файлами. При публикации сервер рассчитывает матожидание в `expected_request_count`. Значение СКО вводится в форме и сохраняется в `request_count_stddev`. Черновики и ранее созданные записи могут иметь пустое СКО.

## РК. Дополнительные атрибуты паттернов

После `venv/bin/alembic upgrade head` в PostgreSQL доступны справочник `pattern_attributes` с примерами «Канал трафика» и «Окно наблюдения» и таблица значений `pattern_attribute_values`. У значения отдельный первичный ключ `id`. Ограничение `UNIQUE(pattern_id, attribute_id)` допускает одно значение атрибута для каждого паттерна.

`GET /api/load_patterns/attributes` загружает справочник для формы перед кнопкой «Далее». При создании черновика, публикации или сохранении через `PATCH /api/load_patterns/{id}/attributes` передаются `attribute_id` и `value`. `GET /api/load_patterns/{id}/attributes` возвращает значения паттерна и остальные определения с пустым `value`.

Для показа заполните «Канал трафика» на своей карточке, затем откройте другую карточку и сравните значения. Названия добавляются и переименовываются через справочник в PostgreSQL. После правки обновите обе страницы.

```sql
UPDATE pattern_attributes
SET name = 'Источник трафика'
WHERE name = 'Канал трафика';
```
