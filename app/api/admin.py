"""Moderation from the server's shell (there is no admin page on purpose).

    docker compose exec api python admin.py list
    docker compose exec api python admin.py names                   name<TAB>since, one per line
                                                                    (app/scripts/delete-user.sh)
    docker compose exec api python admin.py rename <name> <new name>
    docker compose exec api python admin.py delete <name>
    docker compose exec -T api python admin.py password <name> < file   new password from stdin
                                                                        (app/scripts/set-password.sh)

    docker compose exec -T api python admin.py backup > file        a consistent copy of the database
                                                                    (app/scripts/backup-db.sh)

Pixel-Link (short links):

    docker compose exec api python admin.py links [text]           newest links, or those whose code,
                                                                    destination or owner contains text
    docker compose exec api python admin.py links reported         reported links
    docker compose exec api python admin.py links block <code>     no more redirect; the owner can't undo it
    docker compose exec api python admin.py links unblock <code>   allowed again (reports cleared)
    docker compose exec api python admin.py links dismiss <code>   reports cleared, link stays as it is
    docker compose exec api python admin.py links delete <code>
"""

import os
import re
import shutil
import sys

import db
import linkdb
import security


def find(name: str):
    user = db.user_by_name(name)
    if not user:
        sys.exit(f"Kein Konto „{name}“.")
    return user


def set_password(name: str, password: str) -> None:
    """A new password, set by the server's admin (the password comes on stdin, so it never shows
    in the process list). Every device of the account is logged out; the recovery code stays.
    The site's rules are only a warning here: the admin may choose any password."""
    user = find(name)
    password = password.removesuffix("\n")
    if not password:
        sys.exit("Kein Passwort angegeben.")
    if len(password) > security.PASSWORD_MAX:
        sys.exit(f"Höchstens {security.PASSWORD_MAX} Zeichen.")
    db.set_password(user["id"], security.hash_password(password))
    db.delete_all_sessions(user["id"])
    print(f"Neues Passwort für {user['name']} gesetzt; alle Geräte sind abgemeldet.")
    if problem := security.password_problem(password, user["name"]):
        print(f"Hinweis: auf der Seite selbst wäre es nicht erlaubt ({problem})")


def backup() -> None:
    """A copy of the database on stdout, consistent while the API is writing (a plain copy of the
    file would miss what is still in the WAL). It passes through the volume: /tmp is too small."""
    path = f"{db.FILE}.backup"
    if os.path.exists(path):
        os.remove(path)
    try:
        db._run("VACUUM INTO ?", path)
        with open(path, "rb") as f:
            shutil.copyfileobj(f, sys.stdout.buffer)
    finally:
        if os.path.exists(path):
            os.remove(path)


def links(args: list[str]) -> None:
    command = args[0] if args else ""
    if command == "reported":
        rows = linkdb.reported()
        for r in rows:
            status = "gesperrt" if r["blocked"] else ("aus" if not r["enabled"] else "aktiv")
            print(f"/s/{r['code']:<33} {r['reports']:>3}× gemeldet, zuletzt {r['reported_at'][:16]}  {status:<8} "
                  f"von {r['owner'] or '-'}\n    → {r['target']}")
        print(f"{len(rows)} gemeldete Links")
    elif command in ("block", "unblock", "dismiss", "delete") and len(args) == 2:
        code = args[1].removeprefix("/s/")
        done = {
            "block": lambda: linkdb.set_blocked(code, True),
            "unblock": lambda: linkdb.set_blocked(code, False),
            "dismiss": lambda: linkdb.clear_reports(code),
            "delete": lambda: linkdb.delete_code(code),
        }[command]()
        if not done:
            sys.exit(f"Kein Link /s/{code}.")
        print({"block": "gesperrt", "unblock": "wieder erlaubt", "dismiss": "Meldungen gelöscht",
               "delete": "gelöscht"}[command] + f": /s/{code}")
    elif len(args) <= 1:
        rows = linkdb.search(args[0] if args else "")
        for r in rows:
            status = "gesperrt" if r["blocked"] else ("aus" if not r["enabled"] else "aktiv")
            reports = f", {r['reports']}× gemeldet" if r["reports"] else ""
            print(f"/s/{r['code']:<33} {r['clicks']:>6} Aufrufe  {status:<8} von {r['owner'] or '-'}, "
                  f"{r['created_at'][:10]}{reports}\n    → {r['target']}")
        print(f"{len(rows)} Links (höchstens 50)")
    else:
        print("Befehle: links [text] | links reported | links block|unblock|dismiss|delete <code>")


def main(args: list[str]) -> None:
    command = args[0] if args else ""
    if command == "list":
        users = db.list_users()
        for u in users:
            note = "" if u["leaderboards"] else "  (nicht auf Bestenlisten)"
            print(f"{u['name']:<17} seit {u['created_at'][:10]}{note}")
        print(f"{len(users)} Konten")
    elif command == "names":
        for u in db.list_users():
            print(f"{u['name']}\t{u['created_at'][:10]}")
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
    elif command == "password" and len(args) == 2:
        set_password(args[1], sys.stdin.read())
    elif command == "backup":
        backup()
    elif command == "links":
        links(args[1:])
    else:
        print("Befehle: list | names | rename <name> <neuer name> | delete <name> | password <name> (von stdin) | backup | links …")


if __name__ == "__main__":
    main(sys.argv[1:])
