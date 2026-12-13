import secrets
from contextlib import ExitStack
import http.client
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from survival import external_library as ext
from survival import preview
import server as core


def pdf_fixture():
    drawing = b"0.9 0.2 0.1 rg 20 20 160 260 re f\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 300] /Resources << >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(drawing)).encode() + b" >>\nstream\n" + drawing + b"endstream",
    ]
    result = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(result)
    result.extend(b"xref\n0 5\n0000000000 65535 f \n")
    result.extend(b"".join(f"{offset:010} 00000 n \n".encode() for offset in offsets))
    result.extend(f"trailer\n<< /Root 1 0 R /Size 5 >>\nstartxref\n{start}\n%%EOF\n".encode())
    return bytes(result)


def png_fixture(width=2, height=2):
    def chunk(kind, content):
        return struct.pack(">I", len(content)) + kind + content + struct.pack(">I", zlib.crc32(kind + content))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = zlib.compress((b"\x00" + b"\x00\x80\xbf" * width) * height)
    return preview.PNG_SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.stream = tempfile.TemporaryFile()
        self.addCleanup(self.stream.close)
        self.stream.write(pdf_fixture())
        self.stream.flush()
        self.renderer = preview.PdfPreviews()
        self.png = png_fixture()
        patches = ExitStack()
        self.addCleanup(patches.close)
        patches.enter_context(mock.patch.object(preview, "sys", SimpleNamespace(platform="linux")))
        patches.enter_context(mock.patch.object(preview.shutil, "which", side_effect=lambda program: "/bin/" + program))
        self.run_poppler = patches.enter_context(mock.patch.object(
            preview.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, self.png),
        ))

    def test_render_uses_limits_and_cache(self):
        self.assertEqual(self.renderer.render(self.stream, "guide"), self.png)
        self.assertEqual(self.renderer.render(self.stream, "guide"), self.png)
        self.run_poppler.assert_called_once()
        args, kwargs = self.run_poppler.call_args
        fd = self.stream.fileno()
        self.assertEqual(args[0], [
            "/bin/prlimit", "--as=201326592", "--cpu=6", "--", "/bin/pdftoppm",
            "-f", "1", "-l", "1", "-scale-to", "320", "-singlefile", "-png", f"/proc/self/fd/{fd}",
        ])
        self.assertEqual(kwargs["pass_fds"], (fd,))
        self.assertEqual(kwargs["timeout"], 10)

    def test_cache_evicts_least_recently_used(self):
        with mock.patch.object(preview, "MAX_CACHE_BYTES", 2 * len(self.png)):
            for key in ("one", "two", "one", "three"):
                self.renderer.render(self.stream, key)
        self.assertEqual(list(self.renderer.cache), ["one", "three"])
        self.assertEqual(self.renderer.cache_bytes, 2 * len(self.png))
        self.assertEqual(self.run_poppler.call_count, 3)

    def test_size_and_concurrency_limits_before_launch(self):
        with mock.patch.object(preview, "MAX_PDF_BYTES", 1):
            with self.assertRaises(preview.PreviewError) as failure:
                self.renderer.render(self.stream, "large")
            self.assertEqual(failure.exception.code, 415)
        with self.renderer.worker:
            with self.assertRaises(preview.PreviewError) as failure:
                self.renderer.render(self.stream, "busy")
            self.assertEqual(failure.exception.code, 429)
        self.run_poppler.assert_not_called()

    def test_render_failures_leave_cache_empty_and_release_worker(self):
        failures = [
            subprocess.TimeoutExpired("pdftoppm", 10),
            subprocess.CompletedProcess([], 1, b""),
            subprocess.CompletedProcess([], 0, b"sem PNG"),
            subprocess.CompletedProcess([], 0, png_fixture(width=321)),
            subprocess.CompletedProcess([], 0, self.png + bytes(preview.MAX_PNG_BYTES)),
        ]
        self.run_poppler.side_effect = [*failures, subprocess.CompletedProcess([], 0, self.png)]
        for failed_render in failures:
            with self.subTest(failure=type(failed_render).__name__):
                with self.assertRaises(preview.PreviewError) as failure:
                    self.renderer.render(self.stream, "failed")
                self.assertEqual(failure.exception.code, 422)
                self.assertEqual(self.renderer.cache_bytes, 0)
        self.assertEqual(self.renderer.render(self.stream, "failed"), self.png)


class PreviewHTTPFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.data = self.directory / "dados"
        core.ensure_db(self.data)
        self.password = secrets.token_urlsafe(20)
        core.add_user(self.data, "leitor", self.password, "leitor")

    def start_server(self, *, roots=None):
        self.server = core.SurvivalHTTPServer(("127.0.0.1", 0), self.data, roots=roots)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()

        def stop():
            self.server.shutdown()
            thread.join()

        self.addCleanup(stop)

    def request(self, path, method="GET", body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=15)
        try:
            connection.request(method, path, body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def login(self):
        credentials = json.dumps({"username": "leitor", "password": self.password})
        status, headers, _ = self.request("/api/login", "POST", credentials, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        return {"Cookie": headers["Set-Cookie"].split(";", 1)[0]}


class PreviewHTTPTests(PreviewHTTPFixture):
    def setUp(self):
        super().setUp()
        self.pdf = pdf_fixture()
        self.pdf_id = core.add_stream(self.data, "guia.pdf", io.BytesIO(self.pdf), len(self.pdf))
        self.text_id = core.add_stream(self.data, "guia.txt", io.BytesIO(b"guia"), 4)
        self.path = f"/api/files/{self.pdf_id}/preview"
        self.start_server()

    def test_preview_requires_authentication_and_pdf(self):
        with mock.patch.object(self.server.pdf_previews, "render") as renderer:
            self.assertEqual(self.request(self.path)[0], 401)
            auth = self.login()
            self.assertEqual(self.request(f"/api/files/{self.text_id}/preview", headers=auth)[0], 415)
            renderer.assert_not_called()

    def test_reader_gets_preview_and_original_range(self):
        auth = self.login()
        image = png_fixture()
        with mock.patch.object(self.server.pdf_previews, "render", return_value=image):
            status, headers, data = self.request(self.path, headers=auth)
        self.assertEqual((status, headers["Content-Type"], headers["Cache-Control"], data), (200, "image/png", "no-store", image))
        status, headers, data = self.request(f"/api/files/{self.pdf_id}/download", headers={**auth, "Range": "bytes=0-3"})
        self.assertEqual((status, data), (206, b"%PDF"))
        self.assertEqual(headers["Content-Range"], f"bytes 0-3/{len(self.pdf)}")

    def test_missing_renderer_keeps_download_available(self):
        auth = self.login()
        with mock.patch.object(preview.shutil, "which", return_value=None):
            self.assertEqual(self.request(self.path, headers=auth)[0], 503)
        self.assertEqual(self.request(f"/api/files/{self.pdf_id}/download", headers=auth)[2], self.pdf)

    def test_source_changed_during_render_is_rejected(self):
        auth = self.login()
        path = core.data_paths(self.data)[1] / self.pdf_id

        def render(stream, _key):
            original = os.fstat(stream.fileno())
            os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns + 2_000_000_000))
            return png_fixture()

        with mock.patch.object(self.server.pdf_previews, "render", side_effect=render):
            self.assertEqual(self.request(self.path, headers=auth)[0], 409)


@unittest.skipUnless(shutil.which("pdftoppm"), "Poppler indisponível")
class PopplerFixtureTests(unittest.TestCase):
    def test_first_page_fixture_renders_at_320_pixels(self):
        result = subprocess.run(
            [shutil.which("pdftoppm"), "-f", "1", "-l", "1", "-scale-to", "320", "-singlefile", "-png", "-"],
            input=pdf_fixture(), capture_output=True, timeout=10, check=True,
        )
        self.assertTrue(preview._valid_preview(result.stdout))
        self.assertEqual(max(struct.unpack_from(">II", result.stdout, 16)), 320)


@unittest.skipUnless(sys.platform == "linux" and shutil.which("pdftoppm") and shutil.which("prlimit"),
                     "catálogo externo e renderização limitada requerem Linux, Poppler e prlimit")
class LinuxExternalPreviewTests(PreviewHTTPFixture):
    def test_external_pdf_real_renderer_preserves_source_and_rejects_edits(self):
        root = self.directory / "biblioteca-publica"
        root.mkdir()
        path = root / "guia.pdf"
        path.write_bytes(pdf_fixture())
        (root / "invalido.pdf").write_bytes(b"conteudo sem PDF")
        config = self.directory / "externo.json"
        config.write_text(json.dumps({"roots": [{"path": str(root), "category": "Documentos"}]}), encoding="utf-8")
        roots = ext.load_config(config, self.data, core.CATEGORIES, core.ROOT)
        ext.scan(self.data, roots, core.connect, core.safe_filename, 0)
        files = {row["filename"]: row["id"] for row in core.list_files(self.data)}
        self.start_server(roots=roots)
        headers = self.login()
        endpoint = f"/api/files/{files['guia.pdf']}/preview"
        status, _, png = self.request(endpoint, headers=headers)
        self.assertEqual(status, 200)
        self.assertTrue(preview._valid_preview(png))
        self.assertEqual(self.request(endpoint, headers=headers)[2], png)
        self.assertEqual(self.request(f"/api/files/{files['invalido.pdf']}/preview", headers=headers)[0], 422)
        self.assertEqual(path.read_bytes(), pdf_fixture())
        self.assertFalse(list(core.data_paths(self.data)[1].iterdir()))
        path.write_bytes(b"alterado")
        self.assertEqual(self.request(endpoint, headers=headers)[0], 409)
