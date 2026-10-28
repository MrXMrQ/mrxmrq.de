#!/usr/bin/env bash
# Sets a new password for a mrxmrq.de account, from the server's shell (superadmin):
#
#   app/scripts/set-password.sh <name> <password>
#   app/scripts/set-password.sh <name>             asks for it (hidden, twice)
#
# The api container hashes it like the site does (argon2 with the pepper from app/.env); the
# password reaches it on stdin, so it never shows in the container's process list. Every device
# of the account is logged out, the recovery code stays. Any password is accepted; if the site
# itself wouldn't allow it (too short, too common), the script says so.
# Tip: a password given as an argument ends up in the shell history; asking keeps it out.
set -euo pipefail
# only the server's operator: the owner of this checkout (or root). Everyone else stops here; the
# real gate behind it is the Docker socket (root and the docker group only).
if [[ $EUID -ne 0 && $(id -un) != "$(stat -c %U "$(readlink -f "$0")")" ]]; then
	echo "Nur für den Betreiber dieses Servers." >&2
	exit 1
fi
cd "$(dirname "$(readlink -f "$0")")/.."

if [[ $# -lt 1 || $# -gt 2 ]]; then
	echo "Aufruf: $0 <name> [passwort]" >&2
	exit 2
fi
name=$1
if [[ $# -eq 2 ]]; then
	password=$2
else
	read -rsp "Neues Passwort für $name: " password
	echo
	read -rsp "Nochmal: " again
	echo
	if [[ $password != "$again" ]]; then
		echo "Die beiden Eingaben sind verschieden, nichts geändert." >&2
		exit 1
	fi
fi

printf '%s' "$password" | docker compose exec -T api python admin.py password "$name"
