import secrets
import contextlib
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from survival import external_library as external
import server as core


@contextlib.contextmanager
def serve(data, **options):
    with core.SurvivalHTTPServer(('127.0.0.1', 0), data, **options) as server:
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join(timeout=5)


class HttpClient:
    def __init__(self, port, headers=None):
        self.port = port
        self.headers = dict(headers or {})

    def request(self, path, method='GET', body=None, headers=None):
        request_headers = {**self.headers, **(headers or {})}
        if body is not None:
            request_headers['Content-Type'] = 'application/json'
            body = json.dumps(body)
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        try:
            connection.request(method, path, body, headers=request_headers)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def login(self, username, password):
        result = self.request('/api/login', 'POST', {'username': username, 'password': password})
        status, headers, _ = result
        if status == 200:
            self.headers['Cookie'] = headers['Set-Cookie'].split(';', 1)[0]
            response = self.request('/api/me')[2]
            self.headers['X-CSRF-Token'] = json.loads(response)['session']['csrf']
        return result


class TemporaryDataTests(unittest.TestCase):
    password = secrets.token_urlsafe(20)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.data = self.base / 'dados'
        core.ensure_db(self.data)


@unittest.skipUnless(sys.platform == 'linux', 'O catálogo externo usa descritores do Linux')
class ExternalCatalogTests(TemporaryDataTests):
    def setUp(self):
        super().setUp()
        self.root = self.base / 'acervo'
        self.root.mkdir()
        self.file = self.root / 'guia.txt'
        self.file.write_text('agua potavel', encoding='utf-8')
        config = self.base / 'config.json'
        config.write_text(json.dumps({'roots': [{'path': str(self.root), 'category': 'Guias'}]}), encoding='utf-8')
        self.roots = external.load_config(config, self.data, core.CATEGORIES, core.ROOT)

    def scan(self):
        return external.scan(self.data, self.roots, core.connect, core.safe_filename, settle=0)

    def replace_guide(self):
        before = self.file.stat()
        self.file.write_text('agua tratada', encoding='utf-8')
        os.utime(self.file, ns=(before.st_atime_ns, before.st_mtime_ns - 2_000_000_000))

    def test_incremental_reindex_does_not_copy_and_preserves_id(self):
        self.assertEqual(self.scan()['added'], 1)
        first, = core.list_files(self.data, 'potavel')
        self.assertTrue(first['external'])
        self.assertEqual(list((self.data / 'objetos').iterdir()), [])
        self.assertEqual(self.scan()['unchanged'], 1)
        self.replace_guide()
        self.assertEqual(self.scan()['updated'], 1)
        updated, = core.list_files(self.data, 'tratada')
        self.assertEqual(updated['id'], first['id'])
        self.assertNotEqual(updated['sha256'], first['sha256'])
        self.assertEqual(core.list_files(self.data, 'potavel'), [])
        self.assertEqual(core.verify_data(self.data, self.roots), (1, []))

    def test_unconfigured_root_removed_from_catalog_only(self):
        self.scan()
        self.roots = {}
        self.assertEqual(self.scan()['removed'], 1)
        self.assertEqual(core.list_files(self.data), [])
        self.assertTrue(self.file.is_file())

    def test_links_are_excluded_and_replacements_are_unavailable(self):
        other = self.base / 'outro'
        other.mkdir()
        source = other / 'registro.txt'
        source.write_text('registro de teste', encoding='utf-8')
        (self.root / 'atalho.txt').symlink_to(source)
        (self.root / 'outra-pasta').symlink_to(other, target_is_directory=True)
        os.link(source, self.root / 'segundo-nome.txt')
        self.assertEqual(self.scan()['added'], 1)
        self.assertEqual([item['filename'] for item in core.list_files(self.data)], ['guia.txt'])
        self.file.unlink()
        self.file.symlink_to(source)
        total, failures = core.verify_data(self.data, self.roots)
        self.assertEqual((total, len(failures)), (1, 1))

    def test_missing_root_does_not_prune_catalog(self):
        self.scan()
        self.root.rename(self.base / 'movido')
        with self.assertRaises(OSError):
            self.scan()
        self.assertEqual(len(core.list_files(self.data)), 1)

    def test_backup_preserves_original_and_can_be_reindexed_after_restore(self):
        self.scan()
        managed = core.add_stream(self.data, 'arquivo-portal.txt', io.BytesIO(b'portal'), 6)
        backup = self.base / 'backup.zip'
        core.backup_data(self.data, backup)
        core.restore_data(self.data, backup)
        self.assertEqual([item['id'] for item in core.list_files(self.data)], [managed])
        self.assertTrue(self.file.is_file())
        self.assertEqual(self.scan()['added'], 1)

    def test_permissions_range_and_reindex_over_http(self):
        self.scan()
        item, = core.list_files(self.data)
        url = '/api/files/' + item['id']
        core.add_user(self.data, 'admin', self.password, 'admin')
        core.add_user(self.data, 'familia', self.password)
        with serve(self.data, roots=self.roots) as server:
            reader = HttpClient(server.server_port)
            admin = HttpClient(server.server_port)
            self.assertEqual(reader.request(url + '/download')[0], 401)
            self.assertEqual(reader.login('familia', self.password)[0], 200)
            status, headers, data = reader.request(url + '/view', headers={'Range': 'bytes=0-3'})
            self.assertEqual((status, headers['Content-Range'], data), (206, 'bytes 0-3/12', b'agua'))
            self.assertEqual(reader.request(url, 'DELETE')[0], 403)
            self.assertEqual(admin.login('admin', self.password)[0], 200)
            self.assertEqual(admin.request(url, 'DELETE')[0], 403)
            metadata = {'category': 'Manuais', 'description': 'Alteração no painel'}
            self.assertEqual(admin.request(url + '/metadata', 'PUT', metadata)[0], 403)
            self.assertTrue(self.file.is_file())
            self.replace_guide()
            self.assertEqual(reader.request(url + '/download')[0], 409)
            self.assertEqual(self.scan()['updated'], 1)
            status, _, data = reader.request(url + '/download')
            self.assertEqual((status, data), (200, b'agua tratada'))

    def test_missing_config_prevents_opening_indexed_catalog(self):
        self.scan()
        with self.assertRaises(ValueError):
            with core.SurvivalHTTPServer(('127.0.0.1', 0), self.data):
                pass


class ExternalCompatibilityTests(TemporaryDataTests):
    public_url = 'https://survival.example:8446'

    def test_backup_omits_external_catalog_and_unallocated_sqlite_pages(self):
        marker = 'CATALOGO_EXTERNO_NOME_DE_TESTE'
        old_marker = 'TEXTO_EXTERNO_ANTERIOR_DE_TESTE'
        managed = core.add_stream(self.data, 'arquivo-portal.txt', io.BytesIO(b'portal'), 6)
        reference = 'a' * 32
        filename = marker + '.txt'
        with contextlib.closing(core.connect(self.data)) as con:
            con.execute('PRAGMA secure_delete=OFF')
            con.execute(
                'INSERT INTO files(id,filename,mime,size,sha256,category,description,search_text,created_at) '
                'VALUES (?,?,?,?,?,?,?,?,?)',
                (reference, filename, 'text/plain', 12, 'b' * 64, 'Guias', filename, old_marker * 500, 1),
            )
            con.execute(
                'INSERT INTO external_refs(id,root_key,relative_path,stamp) VALUES (?,?,?,?)',
                (reference, 'c' * 64, filename, '999:999:12:999:999'),
            )
            con.commit()
            con.execute('UPDATE files SET search_text=? WHERE id=?', ('conteúdo atual', reference))
            con.commit()
        self.assertIn(old_marker.encode(), (self.data / 'server.sqlite3').read_bytes())
        backup = self.base / 'backup.zip'
        core.backup_data(self.data, backup)
        with zipfile.ZipFile(backup) as archive:
            manifest = json.loads(archive.read('manifest.json'))
            self.assertEqual(manifest['external_catalog_omitted'], 1)
            self.assertEqual(set(manifest['entries']), {'server.sqlite3', f'objetos/{managed}'})
            catalog = archive.read('server.sqlite3')
            self.assertNotIn(marker.encode(), catalog)
            self.assertNotIn(old_marker.encode(), catalog)

    def test_backup_migrates_catalog_without_external_reference_table(self):
        managed = core.add_stream(self.data, 'arquivo-legado.txt', io.BytesIO(b'legado'), 6)
        core.plan_update(self.data, 'meeting', 'Plano anterior')
        core.add_user(self.data, 'familia', self.password)
        with contextlib.closing(core.connect(self.data)) as con, con:
            con.execute('DROP TABLE IF EXISTS external_refs')
        archive = self.base / 'legado.zip'
        self.assertEqual(core.backup_data(self.data, archive)[0], 2)
        core.restore_data(self.data, archive)
        restored, = core.list_files(self.data)
        self.assertEqual((restored['id'], restored['external']), (managed, False))
        self.assertEqual(core.plan_get(self.data)['meeting']['body'], 'Plano anterior')
        self.assertEqual(core.check_password(self.data, 'familia', self.password)['role'], 'leitor')
        self.assertEqual(core.verify_data(self.data), (1, []))

    def test_proxy_requires_loopback_and_valid_https_url(self):
        for url in ('http://survival.example', self.public_url + '/extra', 'https://survival.example:invalid'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                with core.SurvivalHTTPServer(('127.0.0.1', 0), self.data, public_urls=[url]):
                    pass
        with mock.patch.object(core.ThreadingHTTPServer, '__init__') as bind:
            with self.assertRaises(ValueError):
                core.SurvivalHTTPServer(('0.0.0.0', 0), self.data, public_urls=[self.public_url])
            bind.assert_not_called()

    def test_proxy_headers_and_session_access_via_loopback(self):
        core.add_user(self.data, 'admin', self.password, 'admin')
        public_host = 'survival.example:8446'
        with serve(self.data, public_urls=[self.public_url]) as server:
            client = HttpClient(server.server_port, {
                'Host': public_host,
                'Origin': self.public_url,
                'X-Real-IP': '192.0.2.5',
            })
            self.assertEqual(client.request('/api/access')[0], 401)
            self.assertEqual(client.request('/api/health', headers={'Host': 'other.example'})[0], 400)
            for _ in range(5):
                server.login_limiter.fail('192.0.2.9')
            self.assertEqual(client.request('/api/login', 'POST', {}, {'X-Real-IP': '192.0.2.9'})[0], 429)
            self.assertEqual(client.request('/api/login', 'POST', {}, {'Origin': 'http://' + public_host})[0], 403)
            status, headers, _ = client.login('admin', self.password)
            self.assertEqual(status, 200)
            self.assertIn('Secure', headers['Set-Cookie'])
            status, _, payload = client.request('/api/access')
            self.assertEqual(status, 200)
            access = json.loads(payload)
            self.assertEqual((access['scheme'], access['port']), ('https', 8446))
            self.assertEqual(access['access_urls'][0]['url'], self.public_url)
            status, headers, _ = client.request('/api/logout', 'POST')
            self.assertEqual(status, 200)
            self.assertIn('Secure', headers['Set-Cookie'])
