# Хостинг бота HonorTech

> Сайт и Mini App уже развёрнуты на Firebase: **https://honortech.web.app**
> (подробности — в [FIREBASE.md](FIREBASE.md)). Этот файл — про хостинг
> **бота**.

Боту нужны **постоянный процесс** (long polling) и **постоянный диск** под
SQLite (`data/honortech.db`). Входящие порты ему не нужны. Подойдёт любой
Ubuntu VPS; ниже — варианты, включая быстрый туннель и постоянный сервер.

Сайт на Firebase работает отдельно и не требует этого сервера: если бот
лежит, каталог на сайте продолжает открываться.

---

## Вариант 1. Cloudflare Tunnel — 5 минут, бесплатно

Подходит, чтобы сразу проверить Mini App в Telegram. Компьютер должен быть
включён, а бот — запущен.

1. Запусти сайт:

   ```bat
   run_web.bat
   ```

2. Скачай `cloudflared` для Windows:
   <https://github.com/cloudflare/cloudflared/releases/latest>
   (файл `cloudflared-windows-amd64.exe`, переименуй в `cloudflared.exe`).

3. В отдельном окне терминала запусти:

   ```bat
   cloudflared.exe tunnel --url http://127.0.0.1:8000
   ```

   В выводе будет ссылка вида:

   ```text
   https://random-words-1234.trycloudflare.com
   ```

4. Вставь её в `.env` и перезапусти бота:

   ```env
   WEBAPP_URL=https://random-words-1234.trycloudflare.com
   ```

5. Открой бота, нажми «Открыть приложение». Админ внутри Telegram войдёт
   автоматически по `initData`.

**Минусы:** ссылка меняется при каждом запуске туннеля, компьютер и оба
процесса должны работать постоянно. Для постоянного адреса нужен свой домен,
подключённый к Cloudflare:

```bat
cloudflared.exe tunnel login
cloudflared.exe tunnel create honortech
cloudflared.exe tunnel route dns honortech app.example.com
cloudflared.exe tunnel run --url http://127.0.0.1:8000 honortech
```

После этого `WEBAPP_URL=https://app.example.com` не меняется. Туннель можно
поставить службой: `cloudflared.exe service install`.

---

## Вариант 2. Oracle Cloud Always Free — постоянный сервер

Oracle даёт бесплатный ARM-сервер (до 4 CPU / 24 ГБ RAM) или маленький x86.
Карта нужна для регистрации, списаний на Always Free нет.

На этом сервере запускаются **и сайт, и бот**: им нужна одна база `data/`.
Бот работает через long polling, поэтому входящие порты нужны только для
сайта (80 и 443).

### 1. Сервер

1. Создай инстанс **Ubuntu 24.04** (Ampere A1 или VM.Standard.E2.1.Micro).
2. В Security List открой входящие порты **80** и **443**.
3. Зайди по SSH и открой порты в системе. На образах Oracle Cloud Ubuntu
   часто остаются собственные правила iptables, поэтому одного `ufw` мало:

   ```bash
   sudo apt update
   sudo apt install -y python3-venv python3-pip caddy git ufw iptables-persistent
   sudo ufw allow OpenSSH
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw enable
   sudo iptables -I INPUT 1 -p tcp --dport 80 -j ACCEPT
   sudo iptables -I INPUT 1 -p tcp --dport 443 -j ACCEPT
   sudo netfilter-persistent save
   ```

   Если `iptables-persistent` при установке спросит про сохранение правил —
   согласись. После этого проверь, что сайт открывается снаружи.

### 2. Проект

Скопируй папку проекта на сервер (`scp`, `git` или архив), затем:

```bash
cd ~/honortech-bot
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
nano .env
```

В `.env` обязательно:

```env
WEBAPP_URL=https://app.example.com
WEB_ADMIN_PASSWORD=длинный-случайный-пароль
```

Файл `.env` не коммить и не отдавай никому: в нём токен бота.

После заполнения `.env` шаги 3–5 можно выполнить одним скриптом:

```bash
sudo bash deploy/setup-ubuntu.sh
```

Он поставит пакеты, настроит порты, создаст venv, пропишет `WEBAPP_URL`,
включит systemd и Caddy. Ниже — те же действия вручную.

### 3. Домен

Нужен любой домен или бесплатный поддомен, например
[DuckDNS](https://www.duckdns.org): создай `honortech.duckdns.org` и направь
его на публичный IP сервера. Caddy сам получит HTTPS-сертификат.

### 4. Автозапуск

Готовые unit-файлы лежат в `deploy/`. Скопируй их и поправь путь/пользователя,
если проект лежит не в `/home/ubuntu/honortech-bot`:

```bash
sudo cp deploy/honortech-web.service deploy/honortech-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now honortech-web honortech-bot
```

Ниже — те же файлы целиком.

`/etc/systemd/system/honortech-web.service`:

```ini
[Unit]
Description=HonorTech web
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/honortech-bot
ExecStart=/home/ubuntu/honortech-bot/.venv/bin/uvicorn web:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
Restart=always

[Install]
WantedBy=multi-user.target
```

`/etc/systemd/system/honortech-bot.service`:

```ini
[Unit]
Description=HonorTech bot
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/honortech-bot
ExecStart=/home/ubuntu/honortech-bot/.venv/bin/python bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Включи и запусти:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now honortech-web honortech-bot
sudo systemctl status honortech-web honortech-bot
```

### 5. HTTPS через Caddy

`/etc/caddy/Caddyfile`:

```caddy
app.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

```bash
sudo systemctl reload caddy
```

Проверь `https://app.example.com/health` — должно вернуться `{"ok":true}`.
Перезапусти бота после изменения `WEBAPP_URL`:

```bash
sudo systemctl restart honortech-bot
```

### 6. Docker (альтернатива venv)

Если на сервере есть Docker, проект можно запустить одной командой:

```bash
cd ~/honortech-bot
docker compose up -d --build
docker compose ps
```

`docker-compose.yml` поднимает два контейнера — `web` и `bot` — с общим
томом `./data`. Caddy по-прежнему проксирует `127.0.0.1:8000` на домен.

Обновление после изменений:

```bash
docker compose up -d --build
```

Логи бота:

```bash
docker compose logs -f bot
```

Бот работает через long polling, поэтому входящие порты ему не нужны.
Не запускай два экземпляра бота одновременно — Telegram отдаст
`Conflict: terminated by other getUpdates request`.

### 7. Бэкап

Всё состояние лежит в `data/` (база, загрузки, превью) и `.env`. Раз в неделю
скачивай папку `data/` к себе:

```bash
tar -czf ~/honortech-backup-$(date +%F).tar.gz data .env
```

---

## Что не подходит

- **Render / Koyeb / Fly.io и похожие** — бесплатные тарифы часто засыпают, а
  диск временный: после перезапуска SQLite и загруженные файлы могут исчезнуть.
  Постоянный диск там обычно платный. Если выбирать их — нужны внешняя БД
  (Postgres) и объектное хранилище (S3), это уже переделка проекта.
- **Vercel / Netlify** — serverless-платформы без постоянного диска; FastAPI
  придётся переписывать под функции, SQLite и `data/uploads` не подходят.
- **PythonAnywhere free** — нет своего домена и ограничен исходящий интернет;
  ASGI-приложение FastAPI там запускать неудобно.

## Итог

- Показать сайт и Mini App сегодня — **Cloudflare Tunnel**.
- Постоянная бесплатная работа 24/7 — **Oracle Cloud Always Free** + Caddy.
- В обоих случаях не забудь сменить `WEB_ADMIN_PASSWORD` и указать
  `WEBAPP_URL`, иначе кнопка Mini App в боте не появится.
