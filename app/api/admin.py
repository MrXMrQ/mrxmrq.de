"""Moderation from the server's shell (there is no admin page on purpose).

    docker compose exec api python admin.py list
    docker compose exec api python admin.py rename <name> <new name>
    docker compose exec api python admin.py delete <name>
"""

import re
import sys

import db


def find(name: str):
    user = db.user_by_name(name)
    if not user:
        sys.exit(f"Kein Konto „{name}“.")
    return user


def main(args: list[str]) -> None:
    command = args[0] if args else ""
    if command == "list":
        users = db.list_users()
        for u in users:
            note = "" if u["leaderboards"] else "  (nicht auf Bestenlisten)"
            print(f"{u['name']:<17} seit {u['created_at'][:10]}{note}")
        print(f"{len(users)} Konten")
    elif command == "rename" and len(args) == 3:
        user = find(args[1])
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", args[2]) or db.user_by_name(args[2]):
            sys.exit("Neuer Name ungültig oder vergeben.")
        db.rename_user(user["id"], args[2])
        print(f"{user['name']} heißt jetzt {args[2]}.")
    elif command == "delete" and len(args) == 2:
        user = find(args[1])
        db.delete_user(user["id"])
        print(f"{user['name']} gelöscht.")
    else:
        print("Befehle: list | rename <name> <neuer name> | delete <name>")


if __name__ == "__main__":
    main(sys.argv[1:])
