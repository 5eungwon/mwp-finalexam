import tempfile
import unittest
import uuid
from unittest.mock import Mock
import requests
from Edge_System.outbox import Outbox, validate_server_url


class OutboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.box = Outbox(self.tmp.name)
        self.key = str(uuid.uuid4())
        self.metadata = {'client_event_id': self.key, 'title': '5579 test'}
        self.box.enqueue(self.metadata, b'jpeg')
        self.session = Mock()

    def response(self, code):
        response = Mock(status_code=code)
        response.json.return_value = {'id': 1, 'client_event_id': self.key}
        self.session.post.return_value = response

    def test_success_and_duplicate_ack(self):
        for code in [200,201]:
            self.box.enqueue(self.metadata,b'jpeg')
            self.response(code)
            self.assertEqual(self.box.flush('https://test', 'test-token', session=self.session)[0]['status'], 'sent')
            self.assertEqual(self.box.pending(), [])
        self.assertFalse(self.session.post.call_args.kwargs['allow_redirects'])

    def test_network_retry_persists_on_restart(self):
        self.session.post.side_effect = requests.ConnectionError('no connection')
        self.assertEqual(self.box.flush('https://test','test-token',now=0,session=self.session)[0]['status'], 'queued')
        restarted = Outbox(self.tmp.name)
        self.assertEqual(restarted.flush('https://test','test-token',now=1,session=self.session), [])
        self.session.post.side_effect = None
        self.response(201)
        self.assertEqual(restarted.flush('https://test','test-token',now=2,session=self.session)[0]['status'], 'sent')

    def test_terminal_failure_preserved_and_manual_retry(self):
        self.response(401)
        result = self.box.flush('https://test','test-token',now=0,session=self.session)
        self.assertEqual(result[0]['status'], 'blocked')
        self.assertEqual(len(self.box.pending()),1)
        self.response(201)
        self.assertEqual(self.box.flush('https://test','test-token',now=100,session=self.session), [])
        self.assertEqual(self.box.flush('https://test','test-token',now=101,retry_failed=True,session=self.session)[0]['status'],'sent')

    def test_five_failures_stop(self):
        self.response(503)
        for i in range(5):
            result = self.box.flush('https://test','test-token',now=i*100,session=self.session)
        self.assertEqual(result[0]['status'], 'blocked')
        self.assertEqual(self.box.flush('https://test','test-token',now=1000,session=self.session), [])

    def test_redirect_is_not_followed(self):
        self.response(302)
        self.assertEqual(self.box.flush('https://test','test-token',now=0,session=self.session)[0]['status'], 'queued')
        self.assertEqual(len(self.box.pending()), 1)

    def test_uuid_enqueue_does_not_duplicate(self):
        self.box.enqueue(self.metadata,b'jpeg')
        self.assertEqual(len(self.box.pending()),1)

    def test_invalid_response_not_acknowledged(self):
        self.response(200)
        self.session.post.return_value.json.return_value = {'id':99}
        self.assertEqual(self.box.flush('https://test','test-token',now=0,session=self.session)[0]['status'], 'queued')

    def test_secure_origin_validation(self):
        for url in ['http://example.com','https://secret:password@example.com','https://example.com/path','file:///tmp/test']:
            with self.assertRaises(ValueError): validate_server_url(url)
        self.assertEqual(validate_server_url('http://127.0.0.1:8000/'),'http://127.0.0.1:8000')
