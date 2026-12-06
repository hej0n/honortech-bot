# HonorTech на Firebase

Сайт и Mini App развёрнуты на Firebase Hosting и работают без локального
сервера.

## Адреса и доступы

| Что | Значение |
| --- | --- |
| Сайт / Mini App | https://honortech.web.app |
| Админка | https://honortech.web.app/#/admin |
| Email админа | `admin@honortech.app` |
| Пароль админа | `HT-9vK4mR8qZ2xL7t` (хранится в `.env` → `FIREBASE_ADMIN_PASSWORD`) |
| Firebase project | `burmalgram-chat-2026` |
| Hosting site | `honortech` |
| Cloudinary cloud | `vocbhqrv`, preset `burmalgram_unsigned` |

Пароль и токены не публикуй: `.env` и `data/` в репозиторий не попадают.

## Почему проект общий с Burmalgram

Новый Firebase-проект при попытке включить Auth требует billing
(`BILLING_NOT_ENABLED`), а карты нет. В `burmalgram-chat-2026` Auth и
Firestore уже включены и бесплатны (Spark), поэтому HonorTech живёт там же.

Данные изолированы коллекциями с префиксом `ht_`; правила мессенджера не
изменены — в `firestore.rules` только добавлены новые блоки `ht_*`.

Позже, если появится карта, проект можно вынести отдельно: скопировать
коллекции и переключить `firebase-config.js` на новые ключи.

## Коллекции Firestore

| Коллекция | Назначение |
| --- | --- |
| `ht_files` | материалы каталога |
| `ht_meta/config` | название, `bot_username`, `support_username` |
| `ht_admins/{uid}` | uid админа, которому разрешена запись |
| `ht_users/{id}` | пользователи бота для статистики |
| `ht_backup/db` | резервная копия SQLite (base64) для бесплатного хостинга бота |

Правила (`firestore.rules`):

- `ht_files` — читают все, пишет админ; счётчик `downloads` может
  увеличивать любой посетитель ровно на 1;
- `ht_meta` — читают все, пишет админ;
- `ht_admins` — пользователь видит только свою запись;
- `ht_users` — только админ;
- `ht_backup` — только админ.

## Как устроена синхронизация

- **Сайт** читает и пишет Firestore напрямую по REST.
- **Бот** при публикации, изменении и удалении материала вызывает
  `catalog.py`: скачивает файл из Telegram, заливает в Cloudinary и
  записывает карточку в `ht_files` под тем же ID, что и в SQLite.
- Счётчик скачиваний обновляется и в SQLite, и в Firestore.
- Пользователи бота попадают в `ht_users` при `/start`.

Файлы хранятся в двух местах: в Telegram (`file_id` — для выдачи в чате) и
в Cloudinary (`secure_url` — для сайта).

## Как добавить материал

1. Через сайт: `/#/admin` → войти → **Добавить** → заполнить и опубликовать.
2. Через бота: **Админ-панель** → **Добавить файл**. После публикации бот
   сам зальёт файл в Cloudinary и добавит его на сайт.

## Ограничения

- **Автовход в Mini App.** Сейчас внутри Telegram тоже нужно вводить email и
  пароль. Автовход по `initData` требует серверной проверки подписи — это
  следующий этап (например, Cloudflare Worker).
- **Размер файлов.** Telegram Bot API отдаёт боту файлы до ~20 МБ, поэтому
  файл больше 20 МБ бот не сможет перезалить в Cloudinary. На сайте такие
  файлы стоит загружать вручную (Cloudinary тоже имеет лимиты free-плана).
- **Удаление в Cloudinary.** При удалении материала из Firestore сам файл в
  Cloudinary остаётся (unsigned-загрузка не даёт удалять без секрета).
  Периодически чисти Cloudinary вручную.
- **Бот пока не hosted.** Сайт работает без компьютера, но сам бот по-прежнему
  запускается локально (`run.bat`). Бесплатный вариант хостинга бота описан
  в [RENDER.md](RENDER.md).

## Деплой сайта

Файлы сайта лежат в `web/`, конфигурация — в `firebase.json`.

```bash
firebase deploy --only hosting --project burmalgram-chat-2026
```

Если `firebase` не установлен:

```bash
npx firebase-tools deploy --only hosting --project burmalgram-chat-2026
```

Правила Firestore уже применены. При изменении `firestore.rules` надёжнее
опубликовать их через консоль Firebase → Firestore → Rules: CLI на этом
проекте пытается заново создать существующую базу и требует billing.

## Локальный режим

Если `web/firebase-config.js` очистить или Firebase недоступен, сайт
автоматически возвращается на локальный FastAPI (`/api/*`) и SQLite.
Это удобно для разработки без интернета.
