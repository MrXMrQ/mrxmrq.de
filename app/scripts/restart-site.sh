#!/usr/bin/env bash
# Restarts the whole website once: web (nginx), api and the stats exporter get fresh containers
# from the images that are built already (no rebuild, no new code; deploying stays
# `docker compose up -d --build`, see DEV.md). Waits until all three are healthy and checks
# https://mrxmrq.de.
#
#   app/scripts/restart-site.sh
#
# What lives only in memory ends: Pixel-Quiz games, Pixel-Kino rooms and the open lobbies of
# chess, Pixel-Pasch and Pixel-Ships. Accounts, stats and running chess, Pixel-Pasch and
# Pixel-Ships games are stored and go on.
set -euo pipefail
# only the server's operator: the owner of this checkout (or root). Everyone else stops here; the
# real gate behind it is the Docker socket (root and the docker group only).
if [[ $EUID -ne 0 && $(id -un) != "$(stat -c %U "$(readlink -f "$0")")" ]]; then
	echo "Nur für den Betreiber dieses Servers." >&2
	exit 1
fi
cd "$(dirname "$(readlink -f "$0")")/.."

SERVICES=(web api stats-exporter)
WAIT=180 # seconds

echo "Starte die Website neu …"
docker compose up -d --force-recreate

echo -n "Warte, bis alles läuft "
for ((i = 0; i < WAIT; i += 3)); do
	states=$(docker compose ps --format '{{.Service}}={{.Health}}' "${SERVICES[@]}")
	healthy=$(grep -c '=healthy$' <<<"$states" || true)
	if [[ $healthy -eq ${#SERVICES[@]} ]]; then
		echo " fertig."
		break
	fi
	echo -n "."
	sleep 3
done
docker compose ps "${SERVICES[@]}"
if [[ ${healthy:-0} -ne ${#SERVICES[@]} ]]; then
	echo "Nach ${WAIT} s noch nicht alles gesund, Logs: docker compose logs --tail 50" >&2
	exit 1
fi

code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 https://mrxmrq.de/ || true)
if [[ $code == 200 ]]; then
	echo "https://mrxmrq.de antwortet (200)."
else
	echo "https://mrxmrq.de antwortet mit ${code:-nichts}: Cloudflare-Tunnel prüfen (cloudflared)." >&2
	exit 1
fi
