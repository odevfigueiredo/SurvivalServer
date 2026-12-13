import secrets
import concurrent.futures
import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server as core


class ApiClient:
    def __init__(self, base):
        self.base = base
        self.csrf = None
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(self, path, method='GET', body=None, *, csrf=True):
        headers = {}
        payload = None
        if body is not None:
            headers['Content-Type'] = 'application/json'
            payload = json.dumps(body).encode()
        if csrf and self.csrf and method != 'GET':
            headers['X-CSRF-Token'] = self.csrf
        request = urllib.request.Request(self.base + path, payload, headers, method=method)
        return self.send(request)

    def send(self, request):
        try:
            response = self.opener.open(request, timeout=8)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            self.last_headers = response.headers
            return response.status, json.load(response)

    def login(self, username, password):
        status, _ = self.request('/api/login', 'POST', {'username': username, 'password': password})
        if status == 200:
            self.csrf = self.request('/api/me')[1]['session']['csrf']
        return status


class UsersApiTests(unittest.TestCase):
    password = secrets.token_urlsafe(20)
    new_password = secrets.token_urlsafe(20)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / 'dados'
        core.ensure_db(self.data)
        core.add_user(self.data, 'admin', self.password, 'admin')
        core.add_user(self.data, 'familia', self.password)
        server = core.SurvivalHTTPServer(('127.0.0.1', 0), self.data)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'
        self.admin = self.client('admin')

    def test_device_cookie_choice_and_logout(self):
        client = self.client()
        credentials = {"username":"admin", "password":self.password}
        for remember in (False, True):
            self.assertEqual(client.request("/api/login","POST",dict(credentials,remember=remember))[0],200)
            cookie = client.last_headers["Set-Cookie"]
            self.assertEqual("Max-Age=" in cookie,remember)
            self.assertIn("HttpOnly",cookie)
            self.assertIn("SameSite=Strict",cookie)
            client.csrf=client.request("/api/me")[1]["session"]["csrf"]
            self.assertEqual(client.request("/api/logout","POST",{})[0],200)
            self.assertIsNone(client.request("/api/me")[1]["session"])
        self.assertEqual(client.request("/api/login","POST",dict(credentials,remember="false"))[0],400)

    def client(self, username=None):
        client = ApiClient(self.base)
        if username:
            self.assertEqual(client.login(username, self.password), 200)
        return client

    def test_permissions_csrf_and_public_account_fields(self):
        self.assertEqual(self.client().request('/api/users')[0], 401)
        reader = self.client('familia')
        new = {'username': 'apoio', 'password': self.password, 'role': 'admin'}
        self.assertEqual(reader.request('/api/users')[0], 403)
        self.assertEqual(reader.request('/api/users', 'POST', new)[0], 403)
        self.assertEqual(self.admin.request('/api/users', 'POST', new, csrf=False)[0], 403)
        self.assertEqual(self.admin.request('/api/users/familia', 'DELETE', csrf=False)[0], 403)
        self.assertEqual(self.admin.request('/api/users/familia/password', 'PUT',
                                            {'password': self.new_password}, csrf=False)[0], 403)
        status, result = self.admin.request('/api/users')
        self.assertEqual(status, 200)
        self.assertEqual(result['users'], [
            {'username': 'admin', 'role': 'admin', 'created_at': mock.ANY},
            {'username': 'familia', 'role': 'leitor', 'created_at': mock.ANY},
        ])

    def test_create_validate_and_delete_account(self):
        new = {'username': 'apoio', 'password': self.password, 'role': 'admin'}
        for field, invalid in [('username', 'usuário'), ('password', 'curta'), ('role', 'gerente')]:
            with self.subTest(field=field):
                self.assertEqual(self.admin.request('/api/users', 'POST', {**new, field: invalid})[0], 400)
        self.assertEqual(self.admin.request('/api/users', 'POST', new), (201, {'ok': True}))
        self.assertEqual(self.admin.request('/api/users', 'POST', new)[0], 409)
        self.assertEqual(self.admin.request('/api/users/ausente/password', 'PUT', {'password': self.password})[0], 404)
        secondary = self.client('apoio')
        self.assertEqual(secondary.request('/api/users/apoio', 'DELETE')[0], 409)
        self.assertEqual(self.admin.request('/api/users/apoio', 'DELETE'), (200, {'ok': True}))
        self.assertEqual(self.admin.request('/api/users/apoio', 'DELETE')[0], 404)
        self.assertEqual(self.admin.request('/api/users/admin', 'DELETE')[0], 409)
        self.assertEqual(secondary.request('/api/users')[0], 401)
        self.assertEqual(secondary.login('apoio', self.password), 401)
        events = self.admin.request('/api/audit')[1]['events']
        user_events = [(event['username'], event['action'], event['detail']) for event in events
                       if event['action'].startswith('user_')]
        self.assertEqual(user_events, [('admin', 'user_delete', 'apoio'), ('admin', 'user_create', 'apoio')])

    def test_password_change_revokes_target_sessions_and_clears_own_cookie(self):
        readers = [self.client('familia'), self.client('familia')]
        body = {'password': self.new_password}
        self.assertEqual(self.admin.request('/api/users/familia/password', 'PUT', body),
                         (200, {'ok': True, 'reauthenticate': False}))
        for reader in readers:
            self.assertEqual(reader.request('/api/stats')[0], 401)
        self.assertEqual(readers[0].login('familia', self.password), 401)
        self.assertEqual(readers[0].login('familia', self.new_password), 200)
        self.assertEqual(self.admin.request('/api/users')[0], 200)
        other_admin_session = self.client('admin')
        self.assertEqual(self.admin.request('/api/users/admin/password', 'PUT', body),
                         (200, {'ok': True, 'reauthenticate': True}))
        self.assertIn('Max-Age=0', self.admin.last_headers['Set-Cookie'])
        self.assertEqual(self.admin.request('/api/users')[0], 401)
        self.assertEqual(other_admin_session.request('/api/users')[0], 401)
        self.assertEqual(readers[0].request('/api/stats')[0], 200)
        self.assertEqual(self.admin.login('admin', self.new_password), 200)
        event = next(event for event in self.admin.request('/api/audit')[1]['events']
                     if event['action'] == 'user_password')
        self.assertEqual((event['username'], event['detail']), ('admin', 'admin'))

    def test_login_in_progress_cannot_reissue_session_after_password_change(self):
        checked, resume = threading.Event(), threading.Event()
        verify = core.verified_user

        def pause_verification(con, username, password):
            user = verify(con, username, password)
            if username == 'familia' and user:
                checked.set()
                if not resume.wait(5):
                    raise TimeoutError('A operação de troca de senha não terminou')
            return user

        reader = self.client()
        with mock.patch.object(core, 'verified_user', side_effect=pause_verification):
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                login = executor.submit(reader.login, 'familia', self.password)
                try:
                    self.assertTrue(checked.wait(5), 'O login não chegou à verificação da senha')
                    status, _ = self.admin.request('/api/users/familia/password', 'PUT', {'password': self.new_password})
                    self.assertEqual(status, 200)
                finally:
                    resume.set()
                self.assertEqual(login.result(timeout=5), 401)
        self.assertEqual(reader.request('/api/me')[1], {'session': None})
        self.assertEqual(reader.login('familia', self.new_password), 200)

    def test_concurrent_admin_deletion_preserves_admin_account(self):
        core.add_user(self.data, 'apoio', self.password, 'admin')
        secondary = self.client('apoio')
        start = threading.Barrier(2, timeout=5)

        def delete(actor, target):
            start.wait()
            return actor.request('/api/users/' + target, 'DELETE')[0]

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            admin_delete = executor.submit(delete, self.admin, 'apoio')
            support_delete = executor.submit(delete, secondary, 'admin')
            self.assertEqual(sorted([admin_delete.result(timeout=8), support_delete.result(timeout=8)]), [200, 401])
            winner = self.admin if admin_delete.result() == 200 else secondary
        users = winner.request('/api/users')[1]['users']
        self.assertEqual(sum(user['role'] == 'admin' for user in users), 1)

    def test_settings_permissions_validation_and_audit(self):
        reader = self.client('familia')
        anonymous = self.client()
        self.assertEqual(anonymous.request('/api/settings')[0], 401)
        self.assertEqual(anonymous.request('/api/portal-settings')[0], 401)
        self.assertEqual(reader.request('/api/settings')[0], 403)
        status, response = self.admin.request('/api/settings')
        self.assertEqual(status, 200)
        self.assertEqual(response['revision'], 0)
        self.assertEqual(response['deployment']['data_directory'], str(self.data.resolve()))
        self.assertFalse(response['deployment']['lan_enabled'])
        original = response['settings']
        self.assertEqual(original['page_size'], 50)
        self.assertEqual(original['session_hours'], 8)
        self.assertEqual(original['upload_limit_mb'], response['limits']['upload_limit_mb'])
        updated = {
            **original, 'name': ' Biblioteca da família ', 'page_size': 20, 'previews': False,
            'session_hours': 2, 'upload_limit_mb': 1, 'hidden_service_ports': [8449],
            'service_ports': {'8450': 9000},
        }
        body = {'settings': updated, 'revision': 0}
        self.assertEqual(reader.request('/api/settings', 'PUT', body)[0], 403)
        self.assertEqual(self.admin.request('/api/settings', 'PUT', body, csrf=False)[0], 403)
        for key, value in (
            ('name', 'a\nb'), ('page_size', 500), ('previews', 1), ('session_hours', 0),
            ('session_hours', True), ('upload_limit_mb', 513), ('hidden_service_ports', [8446]),
            ('hidden_service_ports', [8449, 8449]), ('service_ports', {'8449': 8446}),
            ('service_ports', {'8450': '9000'}), ('service_ports', {'9876': 9875}),
            ('command', 'unexpected'),
        ):
            with self.subTest(key=key, value=value):
                self.assertEqual(self.admin.request('/api/settings', 'PUT', {
                    'settings': {**updated, key: value}, 'revision': 0,
                })[0], 400)
        self.assertEqual(self.admin.request('/api/settings', 'PUT', {'settings': updated, 'revision': True})[0], 400)
        status, response = self.admin.request('/api/settings', 'PUT', body)
        self.assertEqual(status, 200)
        self.assertEqual(response['revision'], 1)
        self.assertEqual(response['settings']['name'], 'Biblioteca da família')
        self.assertEqual(self.admin.request('/api/settings', 'PUT', body)[0], 409)
        self.assertEqual(self.admin.request('/api/settings', 'PUT', {
            'settings': response['settings'], 'revision': 1,
        })[1]['revision'], 1)
        self.assertEqual(reader.request('/api/portal-settings'), (200, {
            'name': 'Biblioteca da família', 'page_size': 20, 'previews': False,
            'hidden_service_ports': [8449], 'service_ports': {'8450': 9000},
        }))
        self.assertEqual(reader.request('/api/files?page=1')[1]['page_size'], 20)
        self.assertEqual(reader.request('/api/files?page=1&page_size=30')[1]['page_size'], 30)
        new_session = self.client()
        self.assertEqual(new_session.request('/api/login', 'POST', {
            'username': 'familia', 'password': self.password,
        })[0], 200)
        self.assertIn('Max-Age=7200', new_session.last_headers['Set-Cookie'])
        self.assertEqual(reader.request('/api/stats')[0], 200)
        for size, expected_status in ((1024**2 + 1, 413), (12, 201)):
            request = urllib.request.Request(self.base + '/api/files/upload?filename=exemplo.txt', b'x' * size,
                                             {'X-CSRF-Token': self.admin.csrf}, method='POST')
            self.assertEqual(self.admin.send(request)[0], expected_status)
        events = self.admin.request('/api/audit')[1]['events']
        self.assertEqual(sum(event['action'] == 'settings_update' for event in events), 1)
        backup = self.data.parent / 'backup.zip'
        restored = self.data.parent / 'restaurado'
        core.backup_data(self.data, backup)
        core.restore_data(restored, backup)
        with core.contextlib.closing(core.connect(restored)) as con:
            settings, revision = core.portal_settings(con, 512)
        self.assertEqual((settings, revision), (response['settings'], 1))

    def test_reader_changes_own_password(self):
        reader = self.client('familia')
        other = self.client('familia')
        path = '/api/me/password'
        body = {'current_password': self.password, 'new_password': self.new_password}
        self.assertEqual(self.client().request(path, 'PUT', body)[0], 401)
        self.assertEqual(reader.request(path, 'PUT', body, csrf=False)[0], 403)
        self.assertEqual(reader.request(path, 'PUT', {**body, 'current_password': 'incorreta'})[0], 403)
        self.assertEqual(reader.request(path, 'PUT', {**body, 'new_password': 'curta'})[0], 400)
        self.assertEqual(reader.request(path, 'PUT', body), (200, {'ok': True}))
        self.assertIn('Max-Age=0', reader.last_headers['Set-Cookie'])
        self.assertEqual(other.request('/api/stats')[0], 401)
        self.assertEqual(reader.login('familia', self.password), 401)
        self.assertEqual(reader.login('familia', self.new_password), 200)
        self.assertEqual(self.admin.request('/api/settings')[0], 200)

    def test_authenticated_json_attachments(self):
        reader = self.client('familia')
        pins = '/api/ruby4-family/pin/download'
        manifest = '/api/manifest/download'
        self.assertEqual(self.client().request(manifest)[0], 401)
        self.assertEqual(self.client().request(pins)[0], 401)
        status, result = reader.request(manifest)
        self.assertEqual(status, 200)
        self.assertEqual(result['format'], 'survival-server-manifest-v1')
        self.assertIn('attachment;', reader.last_headers['Content-Disposition'])
        self.assertEqual(reader.request(pins)[0], 404)
        private = {'pins': ['exemplo']}
        self.assertEqual(reader.request('/api/ruby4-family', 'POST', {'action': 'pin_backup', 'payload': private})[0], 200)
        self.assertEqual(reader.request(pins), (200, private))
        self.assertIn('favoritos-survival.json', reader.last_headers['Content-Disposition'])
        self.assertEqual(self.admin.request(pins)[0], 404)
