"""Compare two checkouts on Linux using the same authenticated loopback request."""
import argparse
import http.cookiejar
import json
from pathlib import Path
import secrets
import statistics
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, HTTPCookieProcessor, Request

SETUP = """
import contextlib
import os
from pathlib import Path
import sys
import server

db, password = Path(sys.argv[1]), sys.stdin.readline().strip()
server.ensure_db(db)
server.add_user(db, "familia", password)
with contextlib.closing(server.connect(db)) as con, con:
    con.executemany("INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        (f"{i:032x}", f"Mapa fictício {i:03d}.txt", "text/plain", i, "a" * 64,
         "Guias", "", "texto sintético", i)
        for i in range(1, 51)
    ])
with server.SurvivalHTTPServer(("127.0.0.1", 0), db) as http:
    print(http.server_address[1], flush=True)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
        http.serve_forever()
"""


def benchmark(label, checkout):
    password = secrets.token_urlsafe(20)
    with tempfile.TemporaryDirectory(prefix="ruby5-bench-") as storage:
        with subprocess.Popen(
            [sys.executable, "-B", "-u", "-c", SETUP, storage],
            cwd=checkout, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        ) as service:
            try:
                service.stdin.write(password + "\n")
                service.stdin.close()
                port = int(service.stdout.readline().strip())
                origin = f"http://127.0.0.1:{port}"
                client = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
                login = Request(origin + "/api/login",
                                json.dumps({"username": "familia", "password": password}).encode(),
                                {"Content-Type": "application/json"})
                with client.open(login, timeout=60) as response:
                    assert response.status == 200
                path = origin + "/api/files?page=1&page_size=50"

                def request():
                    with client.open(path, timeout=15) as response:
                        obj = json.load(response)
                        assert obj["total"] == len(obj["files"]) == 50

                for _ in range(10):
                    request()
                times = []
                for _ in range(60):
                    start = time.perf_counter_ns()
                    request()
                    times.append((time.perf_counter_ns() - start) / 1e6)
                rss = next(line.split()[1] for line in Path(f"/proc/{service.pid}/status").read_text().splitlines()
                           if line.startswith("VmRSS:"))
                p95 = statistics.quantiles(times, n=20, method="inclusive")[-1]
                print(f"{label} mediana={statistics.median(times):.3f}ms p95={p95:.3f}ms VmRSS={rss}KiB",
                      flush=True)
            finally:
                service.terminate()
                service.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("ruby5", type=Path)
    args = parser.parse_args()
    if not sys.platform.startswith("linux"):
        parser.error("O benchmark usa métricas Linux em /proc")
    for label, checkout in (("base-a", args.base), ("ruby5-a", args.ruby5),
                            ("ruby5-b", args.ruby5), ("base-b", args.base)):
        benchmark(label, checkout.resolve(strict=True))
