FROM node:24-alpine3.24

WORKDIR /app

COPY projects.json ./
COPY stats-exporter/ ./stats-exporter/

RUN mkdir -p /out && chown node:node /out

USER node

ENV WORLDS_DIR=/worlds \
    OUT_DIR=/out \
    INTERVAL_SEC=300

CMD ["node", "stats-exporter/exporter.mjs"]
