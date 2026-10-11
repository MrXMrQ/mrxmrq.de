FROM node:24-alpine3.24

WORKDIR /app

COPY projects.json ./
COPY stats-exporter/ ./stats-exporter/

RUN apk add --no-cache zip && mkdir -p /out && chown node:node /out

USER node

ENV WORLDS_DIR=/worlds \
    OUT_DIR=/out

CMD ["node", "stats-exporter/exporter.mjs"]
