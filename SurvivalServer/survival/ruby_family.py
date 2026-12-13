"""Shared household board and private map bookmark copies, in a separate SQLite database."""
import contextlib
import datetime
import json
import sqlite3
import time
from pathlib import Path

CHECKS = (
    "Contatos salvos", "Pontos de encontro definidos", "Rotas reconhecidas",
    "Mochilas 72h prontas", "Água e alimentos conferidos", "Medicamentos conferidos",
    "Servidor testado sem internet", "Backup externo verificado",
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, user TEXT, body TEXT, ts INTEGER);
CREATE TABLE IF NOT EXISTS supplies(id INTEGER PRIMARY KEY, name TEXT, quantity TEXT, expires TEXT);
CREATE TABLE IF NOT EXISTS checks(id INTEGER PRIMARY KEY, done INTEGER);
CREATE TABLE IF NOT EXISTS pins(user TEXT PRIMARY KEY, payload TEXT);
"""


def clean(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Campo inválido")
    return value.strip()


def mutate(con, user, body):
    action = body.get("action")
    name = user["username"]
    owner = user.get("pin_owner", name)
    if action == "message":
        message = clean(body.get("text"), 500)
        now = int(time.time())
        last = con.execute("SELECT MAX(ts) FROM messages WHERE user=?", (name,)).fetchone()[0]
        if last is not None and now - last < 2:
            raise ValueError("Aguarde dois segundos")
        con.execute("INSERT INTO messages(user,body,ts) VALUES(?,?,?)", (name, message, now))
        con.execute("DELETE FROM messages WHERE id NOT IN (SELECT id FROM messages ORDER BY id DESC LIMIT 500)")
    elif action == "pin_backup":
        payload = body.get("payload")
        if not isinstance(payload, (dict, list)):
            raise ValueError("JSON de favoritos inválido")
        try:
            serialized = json.dumps(payload, ensure_ascii=False, allow_nan=False)
            if len(serialized.encode("utf-8")) > 100_000:
                raise ValueError("JSON de favoritos muito grande")
        except RecursionError as exc:
            raise ValueError("JSON de favoritos muito aninhado") from exc
        con.execute(
            "INSERT INTO pins VALUES(?,?) ON CONFLICT(user) DO UPDATE SET payload=excluded.payload",
            (owner, serialized),
        )
        if user.get("pin_legacy_owner"):
            con.execute("DELETE FROM pins WHERE user=?", (user["pin_legacy_owner"],))
    elif action == "pin_delete":
        con.execute("DELETE FROM pins WHERE user IN (?,?)", (owner, user.get("pin_legacy_owner")))
    elif user["role"] != "admin":
        raise PermissionError("Somente administradores")
    elif action == "supply_add":
        name = clean(body.get("name"), 100)
        quantity = clean(body.get("quantity"), 60)
        expires = body.get("expires", "")
        if not isinstance(expires, str) or (expires and datetime.date.fromisoformat(expires).isoformat() != expires):
            raise ValueError("Data de validade inválida")
        if con.execute("SELECT COUNT(*) FROM supplies").fetchone()[0] >= 300:
            raise ValueError("Limite de 300 itens")
        con.execute("INSERT INTO supplies(name,quantity,expires) VALUES(?,?,?)", (name, quantity, expires))
    elif action == "supply_delete":
        item = body.get("id")
        if type(item) is not int or item < 1:
            raise ValueError("Suprimento inválido")
        con.execute("DELETE FROM supplies WHERE id=?", (item,))
    elif action == "check":
        item, done = body.get("id"), body.get("done")
        if type(item) is not int or not 0 <= item < len(CHECKS) or type(done) is not bool:
            raise ValueError("Checklist inválido")
        con.execute("INSERT INTO checks VALUES(?,?) ON CONFLICT(id) DO UPDATE SET done=excluded.done", (item, int(done)))
    elif action == "clear_chat":
        con.execute("DELETE FROM messages")
    else:
        raise ValueError("Ação inválida")


def apply(data, user, body=None):
    db = Path(data) / "ruby-family.sqlite3"
    if db.is_symlink():
        raise ValueError("Banco inválido")
    with contextlib.closing(sqlite3.connect(db, timeout=5)) as con:
        con.row_factory = sqlite3.Row
        con.executescript(SCHEMA)
        with con:
            con.execute("BEGIN IMMEDIATE" if body is not None else "BEGIN")
            if body is not None:
                mutate(con, user, body)
            done = {row["id"]: bool(row["done"]) for row in con.execute("SELECT * FROM checks")}
            owner = user.get("pin_owner", user["username"])
            pin = con.execute("SELECT payload FROM pins WHERE user=?", (owner,)).fetchone()
            if pin is None and user.get("pin_legacy_owner"):
                pin = con.execute("SELECT payload FROM pins WHERE user=?", (user["pin_legacy_owner"],)).fetchone()
            messages = con.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 100").fetchall()
            return {
                "messages": [dict(row) for row in reversed(messages)],
                "supplies": [dict(row) for row in con.execute("SELECT * FROM supplies ORDER BY id DESC")],
                "checks": [{"id": i, "name": label, "done": done.get(i, False)} for i, label in enumerate(CHECKS)],
                "pin": json.loads(pin[0]) if pin else None,
            }
