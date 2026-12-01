"""Persistent at-least-once delivery. Server owner+UUID constraint gives one row."""
import fcntl
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse
import requests


def validate_server_url(url, allow_http=False):
    parsed = urlparse(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('', '/'):
        raise ValueError('server URL must be an origin without credentials, path, query or fragment')
    if not parsed.hostname or parsed.scheme not in ('http', 'https'):
        raise ValueError('server URL must use http/https')
    if parsed.scheme != 'https' and parsed.hostname not in ('localhost', '127.0.0.1', '10.0.2.2', '::1') and not allow_http:
        raise ValueError('HTTPS required outside localhost. Use --allow-http only for a trusted development LAN.')
    return url.rstrip('/')


class Outbox:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)

    def enqueue(self, metadata, jpeg):
        key = str(uuid.UUID(metadata['client_event_id']))
        target = self.root / key
        if target.exists():
            return key
        staging = self.root / ('.tmp-' + uuid.uuid4().hex)
        staging.mkdir(mode=0o700)
        try:
            (staging / 'image.jpg').write_bytes(jpeg)
            payload = {'metadata': metadata, 'attempts': 0, 'next_try': 0, 'blocked': False}
            self._save(staging, payload)
            staging.rename(target)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        return key

    def _save(self, directory, data):
        tmp = directory / 'pending.json.tmp'
        with tmp.open('w') as file:
            json.dump(data, file, ensure_ascii=False)
            file.flush()
            os.fsync(file.fileno())
        tmp.replace(directory / 'pending.json')

    def pending(self):
        return sorted(p for p in self.root.iterdir() if p.is_dir() and not p.name.startswith('.'))

    def flush(self, server_url, token, *, now=None, retry_failed=False, session=None, max_batch=3):
        if not token:
            raise ValueError('PETLOG_API_TOKEN is required for upload')
        now = time.time() if now is None else now
        session = session or requests.Session()
        results = []
        with (self.root / '.lock').open('w') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return results
            attempted = 0
            for path in self.pending():
                data = json.loads((path / 'pending.json').read_text())
                if retry_failed:
                    data.update(blocked=False, attempts=0, next_try=0)
                if data['blocked'] or data['next_try'] > now:
                    continue
                if attempted >= max_batch:
                    break
                attempted += 1
                try:
                    with (path / 'image.jpg').open('rb') as image:
                        response = session.post(server_url + '/api/events/', data=data['metadata'],
                                                files={'image': ('capture.jpg', image, 'image/jpeg')},
                                                headers={'Authorization': 'Token ' + token}, timeout=(5, 15), allow_redirects=False)
                    code = response.status_code
                    if code in (200, 201):
                        result = response.json()
                        if str(result.get('client_event_id')) != data['metadata']['client_event_id'] or not isinstance(result.get('id'), int):
                            raise ValueError('unexpected server response')
                        shutil.rmtree(path)
                        results.append({'client_event_id': path.name, 'status': 'sent', 'http': code, 'id': result['id']})
                        continue
                    terminal = 400 <= code < 500 and code not in (408, 429)
                    reason = f'HTTP {code}'
                except (requests.RequestException, ValueError):
                    terminal, reason = False, 'connection_or_response_error'
                data['attempts'] += 1
                data['blocked'] = terminal or data['attempts'] >= 5
                data['next_try'] = now + min(60, 2 ** data['attempts'])
                self._save(path, data)
                results.append({'client_event_id': path.name, 'status': 'blocked' if data['blocked'] else 'queued',
                                'attempts': data['attempts'], 'reason': reason})
        return results
