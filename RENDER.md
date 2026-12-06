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

Репозиторий уже создан: **https://github.com/hej0n/honortech-bot** (public).
В нём нет `.env`, `data/` и токенов — только код.

## Шаг 2. Создай сервис через Blueprint

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/hej0n/honortech-bot)

1. Нажми кнопку выше или открой
   <https://render.com/deploy?repo=https://github.com/hej0n/honortech-bot>.
2. Войди через GitHub.
3. Render прочитает `render.yaml` и создаст сервис `honortech-bot`
   на бесплатном плане.
4. Заполни секреты, которые попросит Render:
   - `BOT_TOKEN`
   - `FIREBASE_ADMIN_PASSWORD`
   - `WEB_ADMIN_PASSWORD` (можно оставить пустым, если локальная админка не нужна)
5. Нажми **Apply** / **Create**.

Первый билд занимает 2–5 минут.

## Шаг 3. Переменные окружения

Остальные переменные `render.yaml` уже прописал:

```text
WEBAPP_URL=https://honortech.web.app
FIREBASE_PROJECT_ID=burmalgram-chat-2026
FIREBASE_ADMIN_EMAIL=admin@honortech.app
FIREBASE_API_KEY=...
CLOUDINARY_CLOUD_NAME=vocbhqrv
CLOUDINARY_UPLOAD_PRESET=burmalgram_unsigned
SUPPORT_USERNAME=what0007
BOT_USERNAME=HonorTechBot
ADMIN_IDS=8678715885,7147214493
SUPPORT_ID=7147214493
```

Если создаёшь сервис вручную (**New → Web Service → Public Git
Repository**), добавь эти переменные и секреты сам.

После добавления секретов Render перезапустит сервис.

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
