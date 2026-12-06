#!/usr/bin/env bash
# Установка HonorTech на Ubuntu (Oracle Cloud Always Free или любой VPS).
# Запускать из папки проекта: sudo bash deploy/setup-ubuntu.sh
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Запусти через sudo: sudo bash deploy/setup-ubuntu.sh"
  exit 1
fi

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="${SUDO_USER:-ubuntu}"
if [[ "$APP_USER" == "root" ]] || ! id -u "$APP_USER" >/dev/null 2>&1; then
  APP_USER="ubuntu"
fi
if ! id -u "$APP_USER" >/dev/null 2>&1; then
  echo "Не найден пользователь $APP_USER. Создай его или запусти скрипт под нужным пользователем."
  exit 1
fi

if [[ ! -f "$APP_DIR/.env" ]]; then
  echo "Нет файла $APP_DIR/.env."
  echo "Скопируй .env.example в .env и заполни BOT_TOKEN, ADMIN_IDS и пароль."
  exit 1
fi

read -r -p "Домен для сайта (например honortech.duckdns.org): " DOMAIN
DOMAIN="${DOMAIN#https://}"
DOMAIN="${DOMAIN#http://}"
DOMAIN="${DOMAIN%%/*}"
if [[ -z "$DOMAIN" ]]; then
  echo "Домен обязателен: без него Caddy не выпустит HTTPS-сертификат."
  exit 1
fi

echo "==> Пакеты"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3-venv python3-pip caddy ufw iptables-persistent curl

echo "==> Порты 80/443"
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
for port in 80 443; do
  if ! iptables -C INPUT -p tcp --dport "$port" -j ACCEPT 2>/dev/null; then
    iptables -I INPUT 1 -p tcp --dport "$port" -j ACCEPT
  fi
done
netfilter-persistent save

echo "==> Python-окружение"
if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$APP_DIR/.venv"
fi
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install --upgrade pip
sudo -u "$APP_USER" "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt"

echo "==> Настройка .env"
if grep -q '^WEBAPP_URL=' "$APP_DIR/.env"; then
  sed -i "s|^WEBAPP_URL=.*|WEBAPP_URL=https://$DOMAIN|" "$APP_DIR/.env"
else
  printf '\nWEBAPP_URL=https://%s\n' "$DOMAIN" >> "$APP_DIR/.env"
fi
chown "$APP_USER:$APP_USER" "$APP_DIR/.env"
chmod 600 "$APP_DIR/.env"
mkdir -p "$APP_DIR/data/uploads" "$APP_DIR/data/previews"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/data"

echo "==> systemd"
for unit in honortech-web honortech-bot; do
  sed \
    -e "s|/home/ubuntu/honortech-bot|$APP_DIR|g" \
    -e "s|^User=ubuntu|User=$APP_USER|" \
    "$APP_DIR/deploy/$unit.service" > "/etc/systemd/system/$unit.service"
done
systemctl daemon-reload
systemctl enable --now honortech-web honortech-bot

echo "==> Caddy"
cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
    encode gzip
    reverse_proxy 127.0.0.1:8000
}
EOF
systemctl enable caddy
systemctl restart caddy

echo "==> Проверка"
sleep 3
curl -fsS "https://$DOMAIN/health" || echo "HTTPS ещё не готов: проверь DNS и логи Caddy."
echo
echo "Готово. Сайт: https://$DOMAIN"
echo "Админка: https://$DOMAIN/#/admin"
echo "Логи бота: journalctl -u honortech-bot -f"
