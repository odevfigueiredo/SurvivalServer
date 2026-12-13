"""Renderização sob demanda de capas PDF com limites e cache em memória."""

from collections import OrderedDict
import os
import shutil
import struct
import subprocess
import sys
import threading


MAX_PDF_BYTES = 128 * 1024**2
MAX_EDGE = 320
MAX_PNG_BYTES = 512 * 1024
MAX_CACHE_ITEMS = 128
MAX_CACHE_BYTES = 12 * 1024**2
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_END = b"\x00\x00\x00\x00IEND\xaeB\x60\x82"


class PreviewError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _valid_preview(result):
    if not 36 <= len(result) <= MAX_PNG_BYTES or not result.startswith(PNG_SIGNATURE) or not result.endswith(PNG_END):
        return False
    if result[8:16] != b"\x00\x00\x00\x0dIHDR":
        return False
    width, height = struct.unpack_from(">II", result, 16)
    return 1 <= width <= MAX_EDGE and 1 <= height <= MAX_EDGE


class PdfPreviews:
    def __init__(self):
        self.cache = OrderedDict()
        self.lock = threading.Lock()
        self.worker = threading.BoundedSemaphore(1)
        self.cache_bytes = 0

    def _cached(self, key):
        with self.lock:
            result = self.cache.get(key)
            if result is not None:
                self.cache.move_to_end(key)
            return result

    def render(self, stream, key):
        fd = stream.fileno()
        if os.fstat(fd).st_size > MAX_PDF_BYTES:
            raise PreviewError(415, "PDF grande demais para miniatura automática")
        cached = self._cached(key)
        if cached is not None:
            return cached
        poppler = shutil.which("pdftoppm") if sys.platform == "linux" else None
        prlimit = shutil.which("prlimit") if poppler else None
        if not poppler or not prlimit:
            raise PreviewError(503, "Renderizador PDF indisponível")
        if not self.worker.acquire(blocking=False):
            raise PreviewError(429, "Prévia ocupada; tente novamente")

        try:
            cached = self._cached(key)
            if cached is not None:
                return cached
            command = [
                prlimit, "--as=201326592", "--cpu=6", "--", poppler,
                "-f", "1", "-l", "1", "-scale-to", str(MAX_EDGE), "-singlefile", "-png",
                f"/proc/self/fd/{fd}",
            ]
            try:
                process = subprocess.run(
                    command, pass_fds=(fd,), stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10, check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                raise PreviewError(422, "Prévia não disponível") from None
            result = process.stdout
            if process.returncode or not _valid_preview(result):
                raise PreviewError(422, "Prévia não disponível")
            with self.lock:
                self.cache[key] = result
                self.cache_bytes += len(result)
                while len(self.cache) > MAX_CACHE_ITEMS or self.cache_bytes > MAX_CACHE_BYTES:
                    _, removed = self.cache.popitem(last=False)
                    self.cache_bytes -= len(removed)
            return result
        finally:
            self.worker.release()
