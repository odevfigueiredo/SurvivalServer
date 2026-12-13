"""Keep the repository's navigation and screenshot gallery usable on GitHub."""
from pathlib import Path
import posixpath
import re
import unittest
from urllib.parse import unquote, urlsplit


APP = Path(__file__).resolve().parents[1]
ROOT = APP.parent
DOCS = APP / "docs"
GALLERY = DOCS / "galeria"
LINK = re.compile(r'''(?:\]\(|\b(?:src|href)=")([^"()\s]+)''')


def local_links(page):
    source = page.read_text(encoding="utf-8")
    parent = page.parent.relative_to(ROOT).as_posix()
    for url in LINK.findall(source):
        parts = urlsplit(url)
        if parts.scheme or parts.netloc or not parts.path:
            continue
        yield posixpath.normpath(posixpath.join(parent, unquote(parts.path)))


class DocumentationTests(unittest.TestCase):
    def test_relative_links(self):
        pages = [ROOT / "README.md", DOCS / "CHANGELOG.md", DOCS / "README.md", DOCS / "README.en.md",
                 DOCS / "GUIA.md", DOCS / "GUIDE.md"]
        pages.extend((ROOT / ".github").glob("*.md"))
        pages.extend(DOCS.glob("*/*.md"))
        for page in pages:
            for link in set(local_links(page)):
                with self.subTest(page=page.name, link=link):
                    self.assertFalse(link.startswith(("../", "/")))
                    target = ROOT / link
                    self.assertTrue(target.exists(), link)
                    self.assertIn(target.name, {p.name for p in target.parent.iterdir()})

    def test_gallery_index(self):
        captures = {p.relative_to(ROOT).as_posix() for p in GALLERY.rglob("*.png")}
        self.assertTrue(captures)
        self.assertEqual(captures - set(local_links(GALLERY / "README.md")), set())
