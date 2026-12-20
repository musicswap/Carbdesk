"""Test the 1RWA simulation over two real, isolated loopback origins."""
import http.client
import json
from pathlib import Path
import tempfile
import unittest

from catalog import ARTICLES
from server import start


EVENTS = '/api/1rwa/events'
RECEIPT = '/api/1rwa/receipt'


class LoopbackMixin:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.reader, self.editor = start(Path(tmp.name) / 'bridge.db')
        for service in (self.reader, self.editor):
            self.addCleanup(service.server_close)
            self.addCleanup(service.shutdown)
        self.token = self.call('/api/workspace')['csrf']

    def call(self, path, obj=None, code=200, *, reader=False, token=None, origin=None):
        service = self.reader if reader else self.editor
        headers = {}
        body = None
        if obj is not None:
            body = json.dumps(obj).encode()
            headers = {
                'Content-Type': 'application/json',
                'X-CarbDesk-Token': self.token if token is None else token,
                'Origin': origin or service.origin,
            }
        conn = http.client.HTTPConnection('127.0.0.1', service.server_port, timeout=5)
        try:
            conn.request('GET' if obj is None else 'POST', path, body, headers)
            res = conn.getresponse()
            data = res.read()
            self.assertEqual(res.status, code, (path, data[:180]))
            self.assertEqual(res.getheader('Cache-Control'), 'no-store')
            return json.loads(data)
        finally:
            conn.close()


class BridgeHTTP(LoopbackMixin, unittest.TestCase):
    def queue(self, name='CD-BRIDGE', version=0):
        article = dict(ARTICLES[0], id=name, version=version, rights='allowed')
        doc = self.call('/api/drafts', article)['article']
        ref = {'id': name, 'version': doc['version']}
        self.call('/api/review', ref)
        return self.call('/api/generate', ref)['packet']['rwa']

    def events(self):
        data = self.call(EVENTS)
        self.assertEqual(data['schema'], 'carbdesk.1rwa.v1')
        return data['events']

    def test_bridge_is_staff_only_and_rejects_cross_origin_writes(self):
        payload = dict(event_id=self.queue()['event_id'], status='accepted')
        self.call(EVENTS, code=404, reader=True)
        self.call(RECEIPT, payload, 404, reader=True)
        self.call(RECEIPT, payload, 403, token='')
        self.call(RECEIPT, payload, 403, origin=self.reader.origin)
        self.assertEqual(self.events()[0]['receipt_status'], 'pending')

    def test_receipt_is_idempotent_and_does_not_publish(self):
        before = self.call('/api/public', reader=True)
        self.assertEqual(self.events(), [])
        event = self.queue()
        pending, = self.events()
        self.assertEqual({k: pending[k] for k in event}, event)
        self.assertEqual(pending['receipt_status'], 'pending')
        self.assertIn('receipt_note', pending)
        self.assertIn('receipt_at', pending)
        payload = dict(event_id=event['event_id'], status='accepted', note='阅' * 240)
        response = self.call(RECEIPT, payload)
        self.assertIs(response['duplicate'], False)
        receipt = response['receipt']
        self.assertTrue(receipt['at'])
        self.assertEqual({k: receipt[k] for k in payload}, payload)
        retry = self.call(RECEIPT, payload)
        self.assertIs(retry['duplicate'], True)
        self.assertEqual(retry['receipt'], receipt)
        self.call(RECEIPT, dict(payload, status='rejected'), 409)
        self.call(RECEIPT, dict(payload, note='修改'), 409)
        accepted, = self.events()
        for key in ('status', 'note', 'at'):
            self.assertEqual(accepted['receipt_' + key], receipt[key])
        self.assertEqual(accepted['stage'], event['stage'])
        self.assertEqual(self.call('/api/desk')['inbox'][0]['receipt_status'], 'accepted')
        self.assertEqual(self.call('/api/public', reader=True), before)

    def test_validation_and_optional_note(self):
        event_id = self.queue()['event_id']
        payload = dict(event_id=event_id, status='rejected')
        for bad in ({}, dict(payload, status='pending'), dict(payload, note='字' * 241),
                    dict(payload, note=123), dict(payload, event_id='')):
            with self.subTest(bad=bad):
                self.call(RECEIPT, bad, 400)
        self.call(RECEIPT, dict(payload, event_id='CD-NONE:RW-HK24:v1'), 404)
        self.assertEqual(self.events()[0]['receipt_status'], 'pending')
        self.assertEqual(self.call(RECEIPT, payload)['receipt']['status'], 'rejected')
        self.assertEqual(self.events()[0]['receipt_status'], 'rejected')

    def test_revoke_and_supersede_only_remove_matching_events(self):
        old = self.queue()
        other = self.queue('CD-OTHER')
        payload = dict(event_id=old['event_id'], status='accepted')
        self.call(RECEIPT, payload)
        latest = self.queue(version=1)
        self.assertCountEqual([e['event_id'] for e in self.events()],
                              [latest['event_id'], other['event_id']])
        self.call(RECEIPT, payload, 404)
        self.call('/api/revoke', dict(id='CD-BRIDGE', version=2))
        self.call(RECEIPT, dict(payload, event_id=latest['event_id']), 404)
        self.assertEqual([e['event_id'] for e in self.events()], [other['event_id']])
        self.assertEqual([e['event_id'] for e in self.call('/api/desk')['inbox']],
                         [other['event_id']])

    def test_loss_of_permission_hides_events_and_blocks_receipts(self):
        from unittest.mock import patch
        from catalog import HK2
        from workflow import src
        event = self.queue()
        with patch.dict(src(HK2), rights='review'):
            self.assertEqual(self.events(), [])
            self.assertEqual(self.call('/api/desk')['inbox'], [])
            self.call(RECEIPT, dict(event_id=event['event_id'],status='accepted'), 404)

    def test_internal_lead_and_editorial_text_are_not_in_events(self):
        self.queue()
        self.call('/api/research', dict(id='IN-TEST', name='仅限内部的测算',
                  stage='Potential', notes='内部标记', version=0, reported_quantity=5000))
        data, = self.events()
        self.assertFalse(data['apply_stage'] or data['auto_publish'] or data['include_in_aum'])
        self.assertTrue({'body','title','summary','notes','leads','reported_quantity','log'}.isdisjoint(data))
        self.assertNotIn('内部标记', str(data))
        self.assertNotIn('5000', str(data))
