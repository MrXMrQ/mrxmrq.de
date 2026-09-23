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

1. rebuild the Docker image
2. run the SvelteKit production build
3. recreate the container if required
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

## Quick Reference

```bash
# Development
npm run dev -- --host

# Test production build
npm run build

# Deploy
docker compose up -d --build
```