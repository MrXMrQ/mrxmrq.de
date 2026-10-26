# mrxmrq.de – Development Workflow

## Start Development Server

```bash
npm run dev -- --host
```

Then open the development server in your browser:

```text
http://<SERVER-IP>:5173
```

This is only intended for local development inside the LAN.

To see real Minecraft stats in development, export them once into `static/data` first (git-ignored):

```bash
npm run stats:dev
```

## Accounts and Games API

The Konto page and the games need the API (Python) next to the dev server:

```bash
npm run api:setup   # once, and again after new requirements (chess: python-chess)
npm run api:dev     # http://127.0.0.1:3000, proxied by Vite under /api
npm run api:test    # its tests (accounts and games)
npm run test:games  # browser logic of the games (node --test)
npm run test:links  # browser helpers of Pixel-Link (node --test)
```

The API also answers the short links under `/s/` (Vite proxies them too); dead links show its JSON in development, the status pages need nginx. Pixel-Link: [docs/links.md](docs/links.md).

Details: [docs/accounts.md](docs/accounts.md); the games: [docs/games.md](docs/games.md).

## Test Production Build

```bash
npm run build
```

If the build completes without errors, the current version is ready to be deployed.

## Deploy New Version

```bash
docker compose up -d --build
```

This will:

1. rebuild the Docker images (`web` and `stats-exporter`)
2. run the SvelteKit production build
3. recreate the containers if required
4. deploy the new version to `https://mrxmrq.de`

## Force Container Recreation

Usually not required:

```bash
docker compose up -d --build --force-recreate
```

## Check Container Status

```bash
docker compose ps
```

## View Logs

```bash
docker compose logs -f
```

## Minecraft Stats

The Minecraft pages get their data from the `stats-exporter` container (logs: `docker compose logs -f stats-exporter`). Registering servers, tracking stats, archiving, world downloads and all settings are described in [docs/minecraft.md](docs/minecraft.md).

## Quick Reference

```bash
# Development
npm run stats:dev
npm run dev -- --host

# Test production build
npm run build

# Deploy
docker compose up -d --build
```