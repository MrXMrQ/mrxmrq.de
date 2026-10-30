# ---------- Build ----------
FROM node:24-alpine3.24 AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Impressum details from app/.env (passed as build args by docker-compose.yml); they are public
# anyway and only end up in the prerendered pages
ARG PUBLIC_IMPRESSUM_NAME=
ARG PUBLIC_IMPRESSUM_STREET=
ARG PUBLIC_IMPRESSUM_CITY=
ARG PUBLIC_IMPRESSUM_EMAIL=
ARG PUBLIC_DATENSCHUTZ_BEHOERDE=
ARG PUBLIC_DATENSCHUTZ_BEHOERDE_URL=
ENV PUBLIC_IMPRESSUM_NAME=$PUBLIC_IMPRESSUM_NAME \
    PUBLIC_IMPRESSUM_STREET=$PUBLIC_IMPRESSUM_STREET \
    PUBLIC_IMPRESSUM_CITY=$PUBLIC_IMPRESSUM_CITY \
    PUBLIC_IMPRESSUM_EMAIL=$PUBLIC_IMPRESSUM_EMAIL \
    PUBLIC_DATENSCHUTZ_BEHOERDE=$PUBLIC_DATENSCHUTZ_BEHOERDE \
    PUBLIC_DATENSCHUTZ_BEHOERDE_URL=$PUBLIC_DATENSCHUTZ_BEHOERDE_URL

RUN npm run build


# ---------- Production ----------
FROM nginxinc/nginx-unprivileged:stable-alpine3.24-slim

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-headers.conf /etc/nginx/nginx-headers.conf
COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 8080