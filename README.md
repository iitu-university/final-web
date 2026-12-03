# Каталог учебных курсов

Финальный проект по дисциплине «Продвинутые веб-технологии». В текущей версии гость просматривает каталог, а студент может зарегистрироваться, поставить лайк, записаться на курс и отменить запись.

[![CI](https://github.com/iitu-university/final-web/actions/workflows/ci.yml/badge.svg)](https://github.com/iitu-university/final-web/actions/workflows/ci.yml)

## Локальный запуск

Нужны Docker и Docker Compose v2. Первая строка клонирует репозиторий и переходит в его папку. В открытом checkout достаточно последних двух строк.

```sh
git clone https://github.com/iitu-university/final-web.git && cd final-web
cp .env.example .env
docker compose up --build --wait
```

| Адрес | Назначение |
| --- | --- |
| [localhost:3000](http://localhost:3000) | Интерфейс |
| [localhost:8000/docs](http://localhost:8000/docs) | REST и контракт OpenAPI |
| [localhost:8000/graphql](http://localhost:8000/graphql) | GraphiQL в режиме разработки |
| [localhost:8000/health](http://localhost:8000/health) | Готовность API и базы |

Compose применяет миграции и заполняет пустую базу. Используйте адрес с именем `localhost` для проверки cookie `Secure` в браузере. Для OrbStack с несколькими установленными Docker-движками можно выполнить `docker --context orbstack compose up --build --wait`.

### Демо-аккаунты

| E-mail | Что показать |
| --- | --- |
| `aigerim@example.test` | Студент с записью |
| `daniyar@example.test` | Другой студент с записью |
| `asel@example.test` | Студент с пустым списком |
| `admin@example.test` | Список записей в аккаунте и административные маршруты API |

Локальный пароль получается добавлением `#local-demo` к полному e-mail. Учётные записи создаются только для пустой базы в режиме разработки. На первом старте Compose отдельно генерирует случайный пароль PostgreSQL в локальном томе. При каждом старте API с пустым `SECRET_KEY` генерируется новый ключ подписи, поэтому сессии нужно открыть заново.

## Проверки

```sh
python -m pip install httpx==0.29.0
python check_all.py
docker compose exec -T api python start.py alembic check
```

`check_all.py` проверяет сценарии первого этапа. Скрипт создаёт уникальные тестовые аккаунты и удаляет временный курс вместе с тестовой записью. Для проверки другого стека передайте `API_URL` и `WEB_URL` в окружении проверяющего процесса.

`docker compose down` останавливает стек и сохраняет данные. `docker compose up --wait` после этого поднимает те же данные.

## Состояние проекта

- [Сценарий промежуточного показа](docs/DEMO.md)
- [Архитектура, матрица доступа и сверка с ТЗ](docs/ARCHITECTURE.md)
- [Использование AI при разработке](docs/AI_USE.md)

Публичное развёртывание запланировано на этап защиты. Для этого понадобится отдельная база данных, HTTPS и серверное окружение с заданными секретами.
