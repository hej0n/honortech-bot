# Бесплатный хостинг бота на Render

Hugging Face Docker Spaces стали платными, поэтому выбран **Render**:
бесплатный web service без карты, **750 часов в месяц** (24/7 в 31-дневном
месяце — 744 часа, помещается), Python/Docker-бот работает как есть.

Сайт при этом остаётся на Firebase: **https://honortech.web.app**.

## Что уже готово

- `Dockerfile` — образ: health-сервер на `$PORT` + бот.
- `space_health.py` — `/health` для проверки и self-ping.
- `deploy/start.sh` — запускает health и `bot.py` вместе.
- `bot.py` — self-ping каждые 10 минут по `RENDER_EXTERNAL_URL`, чтобы
  Render не усыплял сервис (он спит после 15 минут без входящего трафика).
- `catalog.py` — резервная копия SQLite в Firestore (`ht_backup/db`) каждые
  10 минут и сразу после публикации/изменения/удаления. При старте база
  восстанавливается.
- Правила Firestore обновлены: `ht_backup` доступен только админу.

## Что нужно

1. **Аккаунт GitHub** (бесплатно) — Render разворачивает из репозитория.
2. **Аккаунт Render** — регистрация через GitHub или email, карта не нужна.
3. Репозиторий с проектом. Секреты в него не попадают (`.env` исключён).

## Шаг 1. Репозиторий на GitHub

Если репозитория ещё нет:

1. Открой <https://github.com/new>.
2. Имя: `honortech-bot`.
3. Public (для бесплатного Render проще всего) или Private.
4. **Не** добавляй README и `.gitignore` — они уже есть в проекте.
5. Загрузи проект. Если установлен Git:

```bat
cd C:\Users\bur14\PycharmProjects\PythonProject9
git init
git add .
git commit -m "HonorTech bot"
git branch -M main
git remote add origin https://github.com/ТВОЙ_ЛОГИН/honortech-bot.git
git push -u origin main
```

`.env`, `.venv`, `data/` и логи в репозиторий не попадут — они в
`.gitignore`.

## Шаг 2. Создай сервис в Render

1. Зарегистрируйся на <https://render.com> (можно через GitHub).
2. **New** → **Web Service**.
3. Выбери репозиторий `honortech-bot`.
4. Runtime: **Docker** (Render сам найдёт `Dockerfile`).
5. Instance type: **Free**.
6. Region — любой ближайший (Frankfurt).
7. **Create Web Service**.

Первый билд занимает 2–5 минут.

## Шаг 3. Переменные окружения

Render → сервис → **Environment** → **Add Environment Variable**.
Добавь те же значения, что в локальном `.env`:

```text
BOT_TOKEN
ADMIN_IDS
SUPPORT_ID
SUPPORT_USERNAME
BOT_USERNAME
WEBAPP_URL=https://honortech.web.app
WEB_ADMIN_PASSWORD
FIREBASE_API_KEY
FIREBASE_PROJECT_ID
FIREBASE_ADMIN_EMAIL
FIREBASE_ADMIN_PASSWORD
CLOUDINARY_CLOUD_NAME
CLOUDINARY_UPLOAD_PRESET
```

После добавления Render перезапустит сервис.

## Шаг 4. Проверка

- Открой `https://<имя-сервиса>.onrender.com/health` — должно быть
  `{"ok":true}`.
- В Render → **Logs** должно быть:

```text
HonorTech запущен как @HonorTechBot
Start polling
```

- Напиши боту `/start` и `/app`.

## Важно

- **Не запускай бота одновременно локально и на Render** — Telegram выдаст
  `Conflict: terminated by other getUpdates request`.
- **Сон.** Бесплатный Render засыпает после 15 минут без входящих запросов.
  Бот сам пингует свой `/health` каждые 10 минут по `RENDER_EXTERNAL_URL` —
  это входящий запрос, сервис остаётся активным. Если сервис всё же уснул,
  открой его URL в браузере.
- **750 часов.** 24/7 в месяце из 31 дня — 744 часа, запас есть. Если
  израсходовать лимит, Render приостановит бесплатные сервисы до начала
  следующего месяца (карта не нужна).
- **Данные.** Диск Render временный: SQLite восстанавливается из Firestore
  при старте, поэтому каталог и пользователи не теряются. Бэкап — каждые
  10 минут и сразу после изменений.
- **Файлы.** Файл больше ~20 МБ бот не сможет скачать из Telegram и
  перезалить в Cloudinary. Такие материалы добавляй сразу на сайте.
- **Обновление.** После `git push` Render пересоберёт сервис автоматически.

## Если что-то пошло не так

- Build failed → Logs, чаще всего опечатка в `requirements.txt`.
- Бот молчит → проверь `BOT_TOKEN` в Environment и что нет второго
  экземпляра бота.
- Каталог пуст после перезапуска → проверь документ `ht_backup/db` в
  Firestore и что `FIREBASE_ADMIN_EMAIL`/`PASSWORD` заданы.
- Сервис засыпает → открой URL вручную; self-ping включается после старта.
