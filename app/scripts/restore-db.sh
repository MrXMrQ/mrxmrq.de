#!/usr/bin/env bash
# Puts a backup from backup-db.sh back in place of the live database:
#
#   app/scripts/restore-db.sh /home/server/backups/mrxmrq/accounts-2026-10-31.db.gz
#
# Everything since that backup is lost; the current state is saved first (accounts-before-restore-…).
# The api stops for it, so what lives in memory ends: Pixel-Quiz games, Pixel-Kino rooms and the open
# lobbies. It needs the same ACCOUNTS_PEPPER as when the backup was made.
set -euo pipefail
# only the server's operator: the owner of this checkout (or root). Everyone else stops here; the
# real gate behind it is the Docker socket (root and the docker group only).
if [[ $EUID -ne 0 && $(id -un) != "$(stat -c %U "$(readlink -f "$0")")" ]]; then
	echo "Nur für den Betreiber dieses Servers." >&2
	exit 1
fi
here=$(dirname "$(readlink -f "$0")")
cd "$here/.."

if [[ $# -ne 1 || ! -f $1 ]]; then
	echo "Aufruf: $0 <backup.db.gz>" >&2
	exit 2
fi
backup=$(readlink -f "$1")
gunzip -t "$backup"

read -rp "Live-Datenbank durch $(basename "$backup") ersetzen? (j/N): " sure
if [[ ${sure,,} != j && ${sure,,} != ja ]]; then
	echo "Abgebrochen, nichts geändert."
	exit 0
fi

"$here/backup-db.sh" before-restore
docker compose stop api
# the WAL belongs to the old database: left there it would be applied to the restored one
gunzip -c "$backup" | docker compose run --rm --no-deps -T --entrypoint sh api \
	-c 'cat > /data/accounts.db && rm -f /data/accounts.db-wal /data/accounts.db-shm'
docker compose up -d api
echo "Fertig. Die API startet mit dem Stand von $(basename "$backup")."
