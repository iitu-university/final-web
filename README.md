## Локальный запуск

Нужны Docker и Docker Compose v2. Первая строка клонирует репозиторий и переходит в его папку. В открытом checkout достаточно последних двух строк.

```sh
git clone https://github.com/iitu-university/final-web.git && cd final-web
cp .env.example .env
docker compose up --build --wait
```

| Адрес                                                   | Назначение                   |
| ------------------------------------------------------- | ---------------------------- |
| [localhost:3000](http://localhost:3000)                 | Интерфейс                    |
| [localhost:8000/docs](http://localhost:8000/docs)       | REST и контракт OpenAPI      |
| [localhost:8000/graphql](http://localhost:8000/graphql) | GraphiQL в режиме разработки |
| [localhost:8000/health](http://localhost:8000/health)   | Готовность API и базы        |

### Демо-аккаунты студентов

| E-mail                  | Пароль     | Что показать             |
| ----------------------- | ---------- | ------------------------ |
| `artem@example.test`    | `artem`    | Студент с записью        |
| `ilya@example.test`     | `ilya`     | Другой студент с записью |
| `yaroslav@example.test` | `yaroslav` | Студент с пустым списком |
| `dilshat@example.test`  | `dilshat`  | Студент с пустым списком |

### Администратор

| E-mail               | Пароль  | Что показать                                              |
| -------------------- | ------- | --------------------------------------------------------- |
| `admin@example.test` | `admin` | Список записей в аккаунте и административные маршруты API |

Войдите как администратор и откройте [Manage courses](http://localhost:3000/admin/courses).
На этой странице можно создать, изменить или удалить курс. Ссылка **Lessons**
открывает управление уроками. Сначала сохраните черновик урока, затем загрузите
MP4, WebM или MOV. Максимальный размер задаёт `MAX_VIDEO_MB` (по умолчанию 50 МиБ).
Видеофайлы хранятся в именованном томе Docker.

## Python в VS Code

Для подсказок Pylance установите зависимости API в локальное виртуальное окружение:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r api/requirements.txt
```

Проект уже указывает VS Code на `.venv`. Если диагностика не обновилась, выполните **Developer: Reload Window**.

## Проверки

```sh
python -m pip install httpx==0.29.0
python check_all.py
docker compose exec -T api python start.py alembic check
```

`check_all.py` проверяет сценарии первого этапа. Скрипт создаёт уникальные тестовые аккаунты и удаляет временный курс вместе с тестовой записью

`docker compose down` останавливает стек и сохраняет данные. `docker compose up --wait` после этого поднимает те же данные.
