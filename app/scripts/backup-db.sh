#!/usr/bin/env bash
# Backs up the accounts database (accounts, game results, ratings, short links), nightly from cron:
#
#   app/scripts/backup-db.sh                    → <dir>/accounts-<date>.db.gz
#   app/scripts/backup-db.sh before-restore     → <dir>/accounts-before-restore-<date+time>.db.gz
#
#   30 3 * * * /home/server/development/mrxmrq.de/app/scripts/backup-db.sh >> /home/server/backups/mrxmrq/backup.log 2>&1
#
# The folder is on the other disk (sda, Docker is on the NVMe), so a broken disk or `docker compose
# down -v` doesn't take the backups along; a fire does. MRXMRQ_BACKUP_DIR sets another folder.
# Copies are checked before they count and go after 30 days (the Datenschutzerklärung says so).
#
# Without ACCOUNTS_PEPPER from app/.env a backup is useless: no password fits and the daily
# puzzles change. Keep the pepper in the password manager, not next to the backups.
set -euo pipefail
# only the server's operator: the owner of this checkout (or root). Everyone else stops here; the
# real gate behind it is the Docker socket (root and the docker group only).
if [[ $EUID -ne 0 && $(id -un) != "$(stat -c %U "$(readlink -f "$0")")" ]]; then
	echo "Nur für den Betreiber dieses Servers." >&2
	exit 1
fi
cd "$(dirname "$(readlink -f "$0")")/.."

DIR=${MRXMRQ_BACKUP_DIR:-/home/server/backups/mrxmrq}
KEEP_DAYS=30
LABEL=${1:-}

# hashes and game data: for this user only
umask 077
mkdir -p "$DIR"
if [[ -n $LABEL ]]; then
	file="$DIR/accounts-$LABEL-$(date +%F-%H%M%S).db.gz"
else
	file="$DIR/accounts-$(date +%F).db.gz"
fi
tmp="$file.tmp"
check=$(mktemp)
trap 'rm -f "$tmp" "$check"' EXIT

# </dev/null: exec would otherwise wait for input from cron
docker compose exec -T api python admin.py backup </dev/null | gzip -9 >"$tmp"

# a copy only counts if it can be read as a database
gunzip -c "$tmp" >"$check"
users=$(python3 - "$check" <<'PY'
import sqlite3
import sys

db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
result = db.execute("PRAGMA integrity_check").fetchone()[0]
if result != "ok":
    sys.exit(f"integrity_check: {result}")
print(db.execute("SELECT COUNT(*) FROM users").fetchone()[0])
PY
)

mv "$tmp" "$file"
find "$DIR" -maxdepth 1 -name 'accounts-*.db.gz' -mtime +"$KEEP_DAYS" -delete
echo "$(date '+%F %T') $(basename "$file"): $users Konten, $(du -h "$file" | cut -f1)"
