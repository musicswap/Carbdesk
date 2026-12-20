"""Use only fictional material and temporary loopback services."""
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

import export_reader
from test_bridge import LoopbackMixin
import workflow
from catalog import DEMO, SOURCES

REF = dict(id='CD-SOLAR', version=1)
GRANT = dict(url=DEMO, version=1, status='allowed', uses=list(workflow.LOCAL),
             expires=None, reason='SYNTHETIC_ONLY')
REVOKE = dict(GRANT, status='revoked', uses=[])
DRAFT = dict(REF, title='虚构测试标题', body='虚构测试正文', summary='虚构测试摘要',
             source=DEMO, category='项目观察', rights='allowed', asset_id='RW-SOLAR', stage='Potential')


class SourceTests(LoopbackMixin, unittest.TestCase):

    def public(self):
        return self.call('/api/public', reader=True)

    def queue(self):
        packet = self.call('/api/generate', REF)['packet']
        self.assertEqual(self.call('/api/export', REF)['packet'], packet)
        return packet['rwa']

    def assert_hidden(self):
        self.assertNotIn('CD-SOLAR', str(self.public()))
        self.assertNotIn('RW-SOLAR', str(self.public()))
        self.assertEqual(self.call('/api/1rwa/events')['events'], [])
        self.assertEqual(self.call('/api/desk')['inbox'], [])
        for op in ('review', 'preview', 'generate', 'export'):
            self.call('/api/'+op, REF, 403)

    def test_normal_candidate_and_audit(self):
        event = self.queue()
        self.assertEqual(event['stage'], 'Potential')
        self.assertFalse(event['include_in_aum'] or event['apply_stage'] or event['auto_publish'])
        ack = dict(event_id=event['event_id'], status='accepted')
        self.call('/api/1rwa/receipt', ack)
        self.call('/api/sources', REVOKE)
        workflow.init(self.editor.db)
        self.assert_hidden()
        self.call('/api/1rwa/receipt', ack, 404)
        with closing(sqlite3.connect(self.editor.db)) as c:
            self.assertEqual(c.execute('SELECT status FROM receipts').fetchone(), ('accepted',))
            for table in ('packets','inbox'):
                self.assertEqual(c.execute('SELECT active FROM '+table).fetchone(), (0,))
            self.assertEqual(c.execute("SELECT count(*) FROM log WHERE action='source_retired'").fetchone(), (1,))

    def test_expiry_boundary_and_renewal(self):
        with patch('workflow.now', return_value='2030-01-01T00:00:00+00:00'):
            self.call('/api/sources', dict(GRANT, expires='2030-01-01T00:00:01Z'))
            workflow.init(self.editor.db)
            self.queue()
        with patch('workflow.now', return_value='2030-01-01T00:00:01+00:00'):
            self.assert_hidden()
            self.call('/api/sources', dict(GRANT, version=2))
            self.assert_hidden()

    def test_duplicate_conflict_and_invalid_inputs(self):
        for changes in [dict(uses=['unknown']),dict(uses=['manual']*2),dict(uses=None),
                        dict(expires='2030-02-30T00:00:00Z'),dict(expires=''),dict(version=True)]:
            self.call('/api/sources', dict(GRANT, **changes), 400)
        self.call('/api/sources', dict(GRANT,url='https://example.org/unlisted'),403)
        first = self.call('/api/sources', REVOKE)
        retry = self.call('/api/sources', REVOKE)
        self.assertFalse(first['duplicate'])
        self.assertTrue(retry['duplicate'])
        self.assertEqual(first['rule'],retry['rule'])
        self.call('/api/sources', GRANT,409)
        rules = [r for r in self.call('/api/sources')['history'] if r['url']==DEMO]
        self.assertEqual([r['version'] for r in rules],[2,1])

    def test_purpose_isolation(self):
        self.queue()
        self.call('/api/sources', dict(GRANT,uses=['manual','bridge']))
        self.assertNotIn('CD-SOLAR',str(self.public()))
        self.assertEqual(len(self.call('/api/1rwa/events')['events']),1)
        self.call('/api/export',REF,403)
        self.call('/api/preview',REF,403)
        self.call('/api/sources',dict(GRANT,version=2,uses=['manual','preview','export']))
        self.assertIn('CD-SOLAR',str(self.public()))
        self.assertEqual(self.call('/api/1rwa/events')['events'],[])
        self.call('/api/export',REF,403)
        with closing(sqlite3.connect(self.editor.db)) as c:
            for purpose in ('unknown','ai','commercial','marketing','collection','distribution','resale'):
                self.assertFalse(workflow.permitted(c, DEMO, purpose))

    def test_older_preview_does_not_revive(self):
        self.queue()
        self.call('/api/drafts', DRAFT)
        self.call('/api/export',REF,409)
        self.call('/api/sources',REVOKE)
        self.call('/api/sources',dict(GRANT,version=2))
        self.assertNotIn('CD-SOLAR',str(self.public()))
        self.assertNotIn(DRAFT['body'],str(self.call('/api/workspace')))
        history=self.call('/api/history?id=CD-SOLAR')['articles']
        self.assertEqual([d['version'] for d in history],[2,1])
        self.assertTrue(all('body' not in d for d in history))
        self.call('/api/review',dict(REF,version=2),403)
        self.call('/api/drafts',dict(DRAFT,version=2))
        for op in ('review','generate','preview','export'):
            self.call('/api/'+op,dict(REF,version=3))
        self.assertIn(DRAFT['body'],str(self.public()))

    def test_reader_and_static_isolation(self):
        self.call('/api/sources', REVOKE,403,token='')
        self.call('/api/sources', REVOKE,404,reader=True)
        self.call('/api/sources',code=404,reader=True)
        self.call('/api/export', REF,404,reader=True)
        self.assertIn('CD-SOLAR',export_reader.render(self.editor.db))
        self.call('/api/sources',REVOKE)
        for output in (export_reader.render(self.editor.db),str(self.public())):
            for secret in ('SYNTHETIC_ONLY','CD-SOLAR','source_rules','csrf','expires'):
                self.assertNotIn(secret,output)

    def test_plain_reporting_never_creates_assets(self):
        source=dict(url='https://example.org/sector',rights='allowed',date='2030',label='虚构',note='')
        with patch.object(workflow,'SOURCES', SOURCES+[source]):
            with closing(sqlite3.connect(self.editor.db)) as c,c:
                workflow.write_rule(c,dict(GRANT,url=source['url'],at=workflow.now(),uses=['manual','export','preview']))
            before=self.public()['assets']
            self.call('/api/drafts',dict(DRAFT,id='CD-PLAIN',version=0,source=source['url'],asset_id='',stage=''))
            for op in ('review','generate','preview','export'):
                result=self.call('/api/'+op,dict(id='CD-PLAIN',version=1))
                if 'packet' in result:
                    self.assertIsNone(result['packet']['rwa'])
            self.assertEqual(before,self.public()['assets'])
            self.assertFalse(self.call('/api/1rwa/events')['events'])
