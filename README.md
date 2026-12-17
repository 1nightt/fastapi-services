# Список задач и короткие ссылки

Два независимых сервиса на FastAPI. Для каждого приложения при старте создаётся таблица SQLite. Документация доступна в [ToDo](http://127.0.0.1:8000/docs) и [Short URL](http://127.0.0.1:8001/docs).

## Локальный запуск

Из корня проекта в Linux или macOS с Python 3.12 выполните в первом терминале

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r todo_app/requirements.txt -r shorturl_app/requirements.txt
.venv/bin/python -m uvicorn todo_app.main:app --port 8000
```

Во втором терминале из того же каталога запустите сервис ссылок.

```bash
.venv/bin/python -m uvicorn shorturl_app.main:app --port 8001
```

Базы находятся в todo_app/data и shorturl_app/data. Переменная DATA_DIR задаёт другой каталог для конкретного процесса.

## Docker

При наличии Docker Compose v2 достаточно одной команды из корня проекта.

```bash
docker compose up -d --build
```

Для запуска без Compose используйте следующие команды вместо предыдущей.

```bash
docker build -t todo-service:latest todo_app
docker build -t shorturl-service:latest shorturl_app
docker volume create todo_data
docker volume create shorturl_data
docker run -d --name todo -p 127.0.0.1:8000:80 -v todo_data:/app/data todo-service:latest
docker run -d --name shorturl -p 127.0.0.1:8001:80 -v shorturl_data:/app/data shorturl-service:latest
```

При запуске через Compose команда `docker compose down` удаляет контейнеры, но оставляет тома. После `docker compose up -d` задачи и ссылки снова доступны. Не добавляйте флаг -v, если данные нужно сохранить.

## Примеры запросов

```bash
curl --json '{"title":"Сдать проект"}' http://127.0.0.1:8000/items
curl http://127.0.0.1:8000/items
curl --json '{"url":"https://example.org/course?q=api"}' http://127.0.0.1:8001/shorten
```

Для чтения, полной замены и удаления задачи используйте GET, PUT и DELETE по пути /items/{item_id}. Тело PUT содержит обязательное поле title и необязательные description и completed.

В ответе /shorten есть short_id и short_url. GET по short_url возвращает 307 и исходный адрес в Location. GET /stats/{short_id} показывает full_url, число переходов clicks и время создания created_at в UTC. Для неизвестных идентификаторов сервисы возвращают 404, при ошибке в данных — 422.

## Проверка

Освободите порты 8000 и 8001. Нужен curl 7.82 или новее. Команда `.venv/bin/python check.py` запускает оба процесса на временных базах, выполняет запросы, перезапускает процессы и сверяет записи.

Для проверки контейнеров в отдельном тестовом окружении выполните `docker compose build`, затем `python3 check.py --docker`. Тест пересоздаёт контейнеры Compose и использует тома todo_data и shorturl_data. Не запускайте его с рабочими данными.

GitHub Actions собирает и тестирует контейнеры после каждого push в main. Для публикации проверенных образов используется ручной запуск Docker services с флагом publish. Имя пользователя задаётся переменной DOCKERHUB_USERNAME, токен записи хранится в секрете DOCKERHUB_TOKEN.
