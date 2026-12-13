"""Personal launcher artwork and aliases stored inside the Core database."""
import base64
import binascii
import hashlib
import io
import re
import threading

from survival import ruby_discovery

WALLPAPER = "wallpaper"
APP_ID = re.compile(r"(?:[a-f0-9]{32}|legacy-[0-9]{4,5}|core-(?:library|emergency|guide|services|apps))")
DIGEST = re.compile(r"[a-f0-9]{64}")
INPUT_LIMIT = {"icon": 512 * 1024, "wallpaper": 2 * 1024 * 1024}
OUTPUT_LIMIT = {"icon": 160 * 1024, "wallpaper": 512 * 1024}
MAX_JSON = 3 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
MAX_ICONS = 32
MAX_NAMES = 165
_DECODE = threading.BoundedSemaphore(1)


def init_db(con):
    con.execute("""CREATE TABLE IF NOT EXISTS ruby_user_art (
        username TEXT NOT NULL, slot TEXT NOT NULL, digest TEXT NOT NULL, content BLOB NOT NULL,
        PRIMARY KEY(username, slot)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS ruby_user_alias (
        username TEXT NOT NULL, app_id TEXT NOT NULL, name TEXT NOT NULL, icon TEXT NOT NULL, PRIMARY KEY(username, app_id)
    )""")
    con.execute("""CREATE TRIGGER IF NOT EXISTS ruby_user_media_deleted AFTER DELETE ON users
    BEGIN
        DELETE FROM ruby_user_art WHERE username=OLD.username;
        DELETE FROM ruby_user_alias WHERE username=OLD.username;
    END""")
    con.execute("""CREATE TRIGGER IF NOT EXISTS ruby_app_media_deleted AFTER DELETE ON ruby_apps
    BEGIN
        DELETE FROM ruby_user_art WHERE slot=OLD.id;
        DELETE FROM ruby_user_alias WHERE app_id=OLD.id;
    END""")


def _pillow():
    try:
        from PIL import Image, ImageOps, features
        if features.check("webp"):
            return Image, ImageOps
    except (ImportError, OSError):
        pass
    return None


def snapshot(con, username, visible):
    art = {row[0]: row[1] for row in con.execute(
        "SELECT slot,digest FROM ruby_user_art WHERE username=?", (username,))}
    settings = {row[0]: (row[1], row[2]) for row in con.execute(
        "SELECT app_id,name,icon FROM ruby_user_alias WHERE username=?", (username,)) if row[0] in visible}
    return {"catalog": ruby_discovery.APP_ICONS, "originals": ruby_discovery.REFERENCE_ICONS,
            "available": _pillow() is not None, "wallpaper": art.get(WALLPAPER),
            "icons": {slot: digest for slot, digest in art.items() if slot in visible},
            "names": {key: name for key, (name, _) in settings.items() if name},
            "presets": {key: icon for key, (_, icon) in settings.items() if icon}, "limits": INPUT_LIMIT}


def prepare_image(bundle, kind):
    limit = INPUT_LIMIT[kind]
    if not isinstance(bundle, str) or len(bundle) > 4 * ((limit + 2) // 3):
        raise ValueError("Imagem muito grande.")
    try:
        raw = base64.b64decode(bundle, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("Arquivo inválido.") from error
    if not raw or len(raw) > limit:
        raise ValueError("Imagem vazia ou acima do limite.")
    pillow = _pillow()
    if not pillow:
        raise ValueError("O servidor precisa do suporte opcional a imagens personalizadas.")
    image, ops = pillow
    if not _DECODE.acquire(blocking=False):
        raise ValueError("Há uma imagem sendo processada. Tente novamente em instantes.")
    try:
        # Reject animation and excessive dimensions before decoding pixels. Use a clean
        # canvas to discard metadata, profiles, comments and trailing file content.
        with image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as entry:
            if entry.width * entry.height > 12_000_000 or max(entry.size) > 6000:
                raise ValueError("Use uma imagem de até 12 megapixels e 6000 px por lado.")
            if getattr(entry, "n_frames", 1) != 1:
                raise ValueError("Escolha uma imagem sem animação.")
            entry.load()
            art = ops.exif_transpose(entry).convert("RGBA" if kind == "icon" else "RGB")
            if kind == "icon":
                art = ops.pad(art, (224, 224), method=image.Resampling.LANCZOS, color=(0, 0, 0, 0))
            else:
                # Keep the original aspect ratio so a vertical phone photo remains usable.
                art.thumbnail((1600, 1600), image.Resampling.LANCZOS)
            clean = image.new(art.mode, art.size)
            clean.paste(art)
            for quality in (84, 70, 55):
                result = io.BytesIO()
                clean.save(result, format="WEBP", quality=quality, method=3)
                content = result.getvalue()
                if len(content) <= OUTPUT_LIMIT[kind]:
                    return content
    except (OSError, SyntaxError, OverflowError, image.DecompressionBombError) as error:
        raise ValueError("Imagem inválida. Use PNG, JPEG ou WebP estático.") from error
    finally:
        _DECODE.release()
    raise ValueError("Não foi possível comprimir a imagem dentro do limite.")


def validate_action(action, body):
    if action == "wallpaper_clear" and not body:
        return WALLPAPER
    if action == "wallpaper_set" and set(body) == {"bundle"}:
        return WALLPAPER
    if action != "shortcut" or set(body) not in ({"id", "name", "icon"}, {"id", "name", "icon", "bundle"}):
        raise ValueError("Dados de personalização inválidos.")
    slot, name, icon = body["id"], body["name"], body["icon"]
    if not isinstance(slot, str) or not APP_ID.fullmatch(slot):
        raise ValueError("Atalho inválido.")
    if not isinstance(name, str) or not name.isprintable() or len(name) > 80:
        raise ValueError("Use até 80 caracteres no nome.")
    if not isinstance(icon, str) or icon not in ruby_discovery.ICONS | {"", "keep", "upload"}:
        raise ValueError("Ícone inválido.")
    if (icon == "upload") != ("bundle" in body):
        raise ValueError("Envie uma imagem para este ícone.")
    return slot


def apply(con, username, action, slot, body, content=None):
    if action == "shortcut":
        name = body["name"].strip()
        icon = body["icon"]
        preset = icon if icon in ruby_discovery.ICONS else ""
        if name or preset:
            count = con.execute("SELECT count(*) FROM ruby_user_alias WHERE username=? AND app_id<>?",
                                (username, slot)).fetchone()[0]
            if count >= MAX_NAMES:
                raise ValueError("Limite de nomes personalizados atingido.")
            con.execute("""INSERT INTO ruby_user_alias VALUES(?,?,?,?)
                ON CONFLICT(username, app_id) DO UPDATE SET name=excluded.name,icon=excluded.icon""",
                (username, slot, name, preset))
        else:
            con.execute("DELETE FROM ruby_user_alias WHERE username=? AND app_id=?", (username, slot))
        if icon == "keep":
            return
    if content is None:
        con.execute("DELETE FROM ruby_user_art WHERE username=? AND slot=?", (username, slot))
    else:
        if slot != WALLPAPER:
            count = con.execute("""SELECT count(*) FROM ruby_user_art
                WHERE username=? AND slot<>? AND slot<>?""", (username, slot, WALLPAPER)).fetchone()[0]
            if count >= MAX_ICONS:
                raise ValueError("Limite de 32 ícones personalizados por conta.")
        total = con.execute("""SELECT COALESCE(sum(length(content)),0) FROM ruby_user_art
            WHERE NOT (username=? AND slot=?)""", (username, slot)).fetchone()[0]
        if total + len(content) > MAX_TOTAL:
            raise ValueError("A capacidade de imagens do servidor foi atingida.")
        digest = hashlib.sha256(content).hexdigest()
        con.execute("""INSERT INTO ruby_user_art VALUES(?,?,?,?)
            ON CONFLICT(username,slot) DO UPDATE SET digest=excluded.digest,content=excluded.content""",
            (username, slot, digest, content))


def read(con, username, slot, digest):
    row = con.execute("SELECT content FROM ruby_user_art WHERE username=? AND slot=? AND digest=?",
                      (username, slot, digest)).fetchone()
    return row[0] if row else None
