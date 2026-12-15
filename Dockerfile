FROM node:22-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 chromium ffmpeg curl ca-certificates tzdata tini fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund
COPY --chown=node:node baglore ./baglore
COPY --chown=node:node scripts/render_wrap_video.mjs scripts/card_text.mjs ./scripts/
COPY --chown=node:node scripts/video ./scripts/video
COPY --chown=node:node web ./web
RUN mkdir -p /app/.cache /app/outputs/social && chown -R node:node /app

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    BAGLORE_CHROME_PATH=/usr/bin/chromium BAGLORE_CHROME_NO_SANDBOX=1
USER node
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python3", "-m", "baglore.cloud"]
