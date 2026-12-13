"""Build one Ruby update in a new directory, without touching the source checkout."""
import argparse
import ast
import shutil
from runpy import run_path
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGES = ("01-edition", "02-global", "03-catalog", "04-operations")
CSS = "text/css; charset=utf-8"
JS = "application/javascript; charset=utf-8"
STATUS_ROUTE = '        if method == "GET" and path == "/api/ruby-status":'
STATS_ROUTE = '        if method == "GET" and path == "/api/stats":'


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def insert_before(text, anchor, addition):
    if text.count(anchor) != 1:
        raise ValueError(f"Base incompatível: {anchor.strip()}")
    return text.replace(anchor, addition + anchor, 1)


def marked(text, addition, start, end):
    if addition.count(start) != 1 or addition.count(end) != 1:
        raise ValueError("Marcadores inválidos no pacote")
    if text.count(start) != text.count(end) or text.count(start) > 1:
        raise ValueError("Marcadores Ruby inconsistentes na base")
    if start in text:
        left, right = text.index(start), text.index(end)
        if right < left:
            raise ValueError("Marcadores Ruby fora de ordem")
        return text[:left] + addition.rstrip() + text[right + len(end):]
    return text.rstrip() + "\n\n" + addition.rstrip() + "\n"


def add_routes(server, payload, anchor, start, end):
    routes = run_path(str(payload))["ROUTES"]
    if start in server or end in server:
        return marked(server, routes, start, end)
    return insert_before(server, anchor, routes.rstrip() + "\n")


def prepare(stage, source, output):
    assets = source / "static"
    server = read(source / "server.py")
    html = read(assets / "index.html")
    app = read(assets / "app.js")
    required = ('id="shell"', 'id="page-home"', 'id="loginScreen"', "</head>")
    if not all(part in html for part in required) or not all(
        part in app for part in ("let session", "function showPage", "function showApp")
    ):
        raise ValueError("Portal incompatível com os pacotes Ruby")

    package = HERE / STAGES[stage - 1]
    writes = {}
    copies = {}
    if stage == 1:
        if 'APP_VERSION = "0.4.2"' not in server:
            raise ValueError("A Ruby Edition requer a base do servidor 0.4.2")
        if (assets / "ruby.js").exists() and "RUBY-GLOBAL-" in read(assets / "ruby.js"):
            raise ValueError("A base já contém uma atualização Global")
        icons = sorted((package / "web/icons").glob("*.webp"))
        if len(icons) != 16:
            raise ValueError("Pacote de ícones Ruby incompleto")
        types = {"ruby.css": CSS, "ruby.js": JS}
        types.update({f"ruby-icons/{p.name}": "image/webp" for p in icons})
        anchor = "STATIC_TYPES = {\n"
        begin, end = "    # RUBY-ASSETS: start", "    # RUBY-ASSETS: end"
        entries = "\n".join(f'    "{name}": "{mime}",' for name, mime in types.items())
        block = f"{begin}\n{entries}\n{end}\n"
        if begin in server or end in server:
            server = marked(server, block, begin, end)
        else:
            if server.count(anchor) != 1:
                raise ValueError("Tipos MIME do portal incompatíveis")
            server = server.replace(anchor, anchor + block, 1)
        server = add_routes(server, package / "system/patch.py", STATS_ROUTE,
                            "        # RUBY-EDITION-2026: start", "        # RUBY-EDITION-2026: end")
        includes = '  <link rel="stylesheet" href="/ruby.css">\n  <script src="/ruby.js" defer></script>\n'
        if '"/ruby.css"' not in html and '"/ruby.js"' not in html:
            html = insert_before(html, "</head>", includes)
        elif html.count(includes) != 1:
            raise ValueError("Referências Ruby inesperadas no HTML")
        for icon in icons:
            copies[f"static/ruby-icons/{icon.name}"] = icon
    elif 'RUBY-EDITION-2026: start' not in server:
        raise ValueError("A Ruby Edition precisa ser aplicada primeiro")

    for extension in ("css", "js"):
        name = f"ruby.{extension}"
        if stage in (1, 3):
            writes[f"static/{name}"] = read(package / "web" / name)
        elif stage == 2:
            current = read(assets / name)
            if "RUBY-GLOBAL-V3" in current or "RUBY4-BEGIN" in current:
                raise ValueError("Global 2.0 requer a Ruby Edition")
            start = "/* RUBY-GLOBAL-V2: start */" if extension == "css" else "// RUBY-GLOBAL-V2: start"
            end = start.replace("start", "end")
            writes[f"static/{name}"] = marked(current, read(package / "src" / f"global.{extension}"), start, end)
        else:
            current = read(assets / name)
            if "RUBY-GLOBAL-V3" not in current:
                raise ValueError("Ruby 4.0 requer os recursos da Ruby 3.0")
            if extension == "js":
                current = current.replace("RUBY 3.0 · Local por design", "Ruby 4.0")
                current = current.replace("RUBY GLOBAL 3.0", "Ruby 4.0")
            writes[f"static/{name}"] = marked(current, read(package / "web" / f"extra.{extension}"),
                                               "/* RUBY4-BEGIN */", "/* RUBY4-END */")

    if stage == 3:
        current = read(assets / "ruby.js")
        if not any(marker in current for marker in ("RUBY-GLOBAL-V2", "RUBY-GLOBAL-V3")) or "RUBY4-BEGIN" in current:
            raise ValueError("Ruby 3.0 requer Global 2.0")
        server = add_routes(server, package / "system/patch.py", STATUS_ROUTE,
                            "        # RUBY-V3-ZIM-CATALOG: start", "        # RUBY-V3-ZIM-CATALOG: end")
        for icon in (package / "web/icons").glob("*.webp"):
            if not (assets / "ruby-icons" / icon.name).is_file():
                raise ValueError(f"Ícone novo sem tipo registrado: {icon.name}")
            copies[f"static/ruby-icons/{icon.name}"] = icon
    if stage == 4:
        if "RUBY-V3-ZIM-CATALOG: start" not in server:
            raise ValueError("Ruby 4.0 requer a rota ZIM da Ruby 3.0")
        server = add_routes(server, package / "system/patch.py", STATUS_ROUTE,
                            "        # RUBY4-ROUTES-BEGIN", "        # RUBY4-ROUTES-END")
        copies["ruby_family.py"] = package / "system/family.py"
    if stage in (1, 3):
        collector = package / "system/collector.py"
        ast.parse(read(collector), filename=collector.name)
        copies["ruby-collector.py"] = collector
    ast.parse(server, filename="server.py")
    writes.update({"server.py": server, "static/index.html": html})

    output.mkdir(parents=True, exist_ok=False)
    for relative, text in writes.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        write(target, text)
    for relative, origin in copies.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origin, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=range(1, 5), type=int)
    parser.add_argument("source", type=Path, help="cópia da versão anterior")
    parser.add_argument("output", type=Path, help="diretório novo para o código gerado")
    args = parser.parse_args()
    if args.source.resolve() in args.output.resolve().parents or args.source.resolve() == args.output.resolve():
        parser.error("A saída precisa ficar fora da base")
    try:
        prepare(args.stage, args.source, args.output)
    except (ValueError, OSError) as err:
        parser.exit(1, f"{err}\n")
