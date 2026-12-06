FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data/uploads data/previews \
    && chmod +x deploy/start.sh

EXPOSE 7860

# Для Render и других PaaS: health-сервер на $PORT + бот.
# В docker-compose команды web/bot переопределяют этот CMD.
CMD ["bash", "deploy/start.sh"]
