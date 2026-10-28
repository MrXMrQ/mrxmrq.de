#!/usr/bin/env bash
# Lists every mrxmrq.de account (names only, never passwords) with a number and deletes the one
# you pick, from the server's shell (superadmin):
#
#   app/scripts/delete-user.sh
#
#   [1] UserA   seit 2026-10-11
#   [2] UserB   seit 2026-10-20
#   Nummer zum Löschen (leer = abbrechen): 2
#   UserB wirklich endgültig löschen? (j/N): j
#
# Deleting is the same as "Konto löschen" on the site (Art. 17 DSGVO) and can't be undone:
# the account with its stats, streaks, results, settings, sessions and short links is gone at
# once. Games and tournaments played with others stay for them, without any link to the account.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."

# </dev/null: docker would otherwise read (and swallow) what is typed at the prompts
mapfile -t users < <(docker compose exec -T api python admin.py names </dev/null)
if [[ ${#users[@]} -eq 0 ]]; then
	echo "Keine Konten."
	exit 0
fi

for i in "${!users[@]}"; do
	IFS=$'\t' read -r name since <<<"${users[$i]}"
	printf '[%d] %-17s seit %s\n' $((i + 1)) "$name" "$since"
done

read -rp "Nummer zum Löschen (leer = abbrechen): " choice
choice=${choice//[\[\] ]/} # "[2]" works as well as "2"
if [[ -z $choice ]]; then
	echo "Abgebrochen."
	exit 0
fi
if ! [[ $choice =~ ^[0-9]+$ ]] || ((choice < 1 || choice > ${#users[@]})); then
	echo "Keine gültige Nummer, nichts gelöscht." >&2
	exit 1
fi

name=${users[$((choice - 1))]%%$'\t'*}
read -rp "$name wirklich endgültig löschen? (j/N): " sure
if [[ ${sure,,} != j && ${sure,,} != ja ]]; then
	echo "Abgebrochen, nichts gelöscht."
	exit 0
fi
docker compose exec -T api python admin.py delete "$name" </dev/null
