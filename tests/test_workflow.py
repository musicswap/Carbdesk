"""Exercise the local editorial service through its public Python entry points."""
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from catalog import ARTICLES, AS_OF, HK1, HK2, LICENCE, SG
from intake import make_draft
import workflow


class LocalWorkflowTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / 'workflow.sqlite'
        workflow.init(self.db)
        self.c = sqlite3.connect(self.db)
        self.addCleanup(self.c.close)

    def write(self, action, payload):
        with self.c:
            self.c.execute('BEGIN IMMEDIATE')
            return workflow.mutate(self.c, action, payload)

    def reject(self, action, payload, status=None):
        with self.assertRaises(workflow.Rejected) as caught:
            self.write(action, payload)
        if status is not None:
            self.assertEqual(caught.exception.status, status)
        self.assertFalse(self.c.in_transaction)

    @staticmethod
    def draft(index=0, **changes):
        return {**ARTICLES[index], 'id': 'CD-TEST', 'version': 0, 'rights': 'allowed', **changes}

    @staticmethod
    def ref(article):
        return {key: article[key] for key in ('id', 'version')}

    def visible(self):
        return {item['id']: item for item in workflow.public(self.c)['articles']}

    def active(self, article):
        return tuple(self.c.execute(
            f'SELECT COUNT(*) FROM {table} WHERE id=? AND active=1',
            (article['id'],)).fetchone()[0] for table in ('packets', 'inbox'))

    def test_database_reopen_preserves_state(self):
        before = self.visible()
        workflow.init(self.db)
        self.assertEqual(before, self.visible())
        self.assertEqual(len(before), len(ARTICLES))
        self.assertEqual(len(workflow.public(self.c)['assets']), 2)
        for item in before.values():
            for key in ('reviewed', 'rights', 'status'):
                self.assertNotIn(key, item)

    def test_separate_review_generation_and_preview(self):
        # An untrusted client cannot supply its own approval, version or publication state.
        payload = self.draft(status='preview', reviewed=True, auto_publish=True)
        item = self.write('drafts', payload)['article']
        ref = self.ref(item)
        self.assertEqual((item['version'], item['reviewed'], item['status']), (1, False, 'draft'))
        self.reject('generate', ref, 409)
        self.reject('preview', ref, 409)
        self.assertEqual(self.active(item), (0, 0))
        self.assertNotIn(item['id'], self.visible())
        self.assertTrue(self.write('review', ref)['article']['reviewed'])
        self.reject('preview', ref, 409)
        result = self.write('generate', ref)
        packet = result['packet']
        self.assertEqual(packet['status'], 'draft')
        self.assertFalse(packet['auto_publish'])
        self.assertEqual(packet['event_id'], 'CD-TEST:RW-HK24:v1')
        event = packet['rwa']
        self.assertEqual(event['event_id'], packet['event_id'])
        self.assertEqual(event['action'], 'preview_link_only')
        self.assertEqual((event['asset_id'], event['source']), ('RW-HK24', HK2))
        for flag in ('apply_stage', 'include_in_aum', 'auto_publish'):
            self.assertIs(event[flag], False)
        for channel in ('site', 'community', 'video', 'weekly'):
            self.assertIn(HK2, packet[channel])
            self.assertIn('待审稿', packet[channel])
        self.assertNotIn(item['id'], self.visible())
        self.write('preview', ref)
        self.assertEqual(self.visible()[item['id']]['body'], payload['body'])

    def test_no_asset_required_for_statistics(self):
        csv_text = ('Data Series,2023\nPrimary Emissions - Industry,47.3\n'
                    'Primary Emissions - Power,38.7\nPrimary Emissions - Transport,11.7\n')
        payload = make_draft(io.StringIO(csv_text), '2023', AS_OF, confirm_origin=True)
        item = self.write('drafts', payload)['article']
        ref = self.ref(item)
        self.write('review', ref)
        packet = self.write('generate', ref)['packet']
        self.assertIsNone(packet['rwa'])
        self.assertEqual(self.active(item), (1, 0))
        for key in ('site', 'community', 'weekly', 'video'):
            self.assertIn(LICENCE, packet[key])
            self.assertIn(SG, packet[key])
        self.write('preview', ref)
        self.assertEqual(self.visible()[item['id']]['asset_id'], '')
        self.assertEqual(self.visible()[item['id']]['source_date'], '2023')

    def test_repeated_event_is_idempotent(self):
        ref = {'id': 'CD-HK24', 'version': 1}
        first = self.write('generate', ref)
        self.assertEqual(first, self.write('generate', ref))
        self.assertEqual(self.active(ref), (1, 1))
        self.assertEqual(len(workflow.public(self.c)['assets']), 2)

    def test_same_event_changed_content_aborts_both_writes(self):
        ref = {'id': 'CD-HK24', 'version': 1}
        packet = self.write('generate', ref)['packet']
        # Simulate a conflicting event already held by the local receiver.
        with self.c:
            self.c.execute('DELETE FROM packets WHERE event=?', (packet['event_id'],))
            self.c.execute("UPDATE inbox SET doc='{}' WHERE event=?", (packet['event_id'],))
        self.reject('generate', ref, 409)
        self.assertEqual(self.active(ref), (0, 1), 'failed generation left a partial packet')

    def test_new_version_resets_review_and_removes_stale_outputs(self):
        old = {'id': 'CD-HK24', 'version': 1}
        self.write('generate', old)
        payload = self.draft(**old, body='新版本尚未审核。', reviewed=True)
        item = self.write('drafts', payload)['article']
        ref = self.ref(item)
        self.assertEqual((ref['version'], item['reviewed']), (2, False))
        self.assertEqual(self.active(ref), (0, 0))
        self.assertNotIn(payload['body'], workflow.encode(workflow.public(self.c)))
        for action in ('review', 'generate', 'revoke', 'preview'):
            self.reject(action, old, 409)
        self.reject('drafts', payload, 409)
        self.reject('generate', ref, 409)
        self.write('review', ref)
        packet = self.write('generate', ref)['packet']
        self.assertIn(payload['body'], packet['site'])
        self.assertTrue(packet['event_id'].endswith(':v2'))
        self.write('preview', ref)
        self.assertEqual(self.visible()[ref['id']]['version'], 2)

    def test_revoked_article_does_not_reappear_after_restart(self):
        ref = {'id': 'CD-HK24', 'version': 1}
        self.write('generate', ref)
        self.write('revoke', ref)
        workflow.init(self.db)
        self.assertNotIn('CD-HK24', self.visible())
        self.assertNotIn('RW-HK24', [a['id'] for a in workflow.public(self.c)['assets']])
        self.assertEqual(self.active(ref), (0, 0))
        for action in ('generate', 'preview', 'review'):
            self.reject(action, ref, 403)
        self.reject('drafts', self.draft(**ref), 403)

    def test_downgrading_rights_removes_previous_preview(self):
        ref = {'id': 'CD-HK24', 'version': 1}
        self.write('generate', ref)
        private = self.draft(**ref, body='PRIVATE_RECORD', rights='private')
        ref = self.ref(self.write('drafts', private)['article'])
        self.assertEqual(self.active(ref), (0, 0))
        self.assertNotIn('CD-HK24', self.visible())
        self.assertNotIn('PRIVATE_RECORD', workflow.encode(workflow.public(self.c)))
        for action in ('review', 'generate', 'preview'):
            self.reject(action, ref, 403)

    def test_untrusted_source_cannot_get_approval(self):
        for n, url in enumerate(('https://example.org/unverified', SG+'?wrong=1',
                                 'https://verra.org/verra-website-terms-and-conditions-of-use/')):
            with self.subTest(source=url):
                payload = self.draft(1, id=f'CD-UNCHECKED-{n}', source=url)
                item = self.write('drafts', payload)['article']
                self.assertEqual(item['rights'], 'review')
                self.reject('review', self.ref(item), 403)
                self.reject('generate', self.ref(item), 403)
                self.assertNotIn(item['id'], self.visible())

    def test_public_and_generator_recheck_revoked_source(self):
        hk = {'id': 'CD-HK24', 'version': 1}
        with patch.dict(workflow.src(HK2), rights='review'):
            self.assertNotIn('CD-HK24', self.visible())
            self.reject('generate', hk, 403)

    def test_invalid_payload_cannot_change_database(self):
        for change in ({'id':'bad id'}, {'title':' '}, {'body':None}, {'source':''},
                       {'source':'http://example.org'}, {'category':'Unknown'},
                       {'rights':'public'}, {'version':False}, {'version':1.0},
                       {'version':-1}, {'version':2**53}, {'asset_id':''},
                       {'asset_id':'RW-UNLISTED'}, {'stage':'Potential'}):
            with self.subTest(change=change):
                self.reject('drafts', self.draft(**change))
                self.assertIsNone(workflow.latest(self.c, 'CD-TEST'))

    def test_unverified_claims_or_evidence_mismatch(self):
        for i, data in enumerate((self.draft(source=HK1), self.draft(source=SG),
                                  self.draft(2, summary='项目已经确定发行'),
                                  self.draft(2, body='已获项目方承诺'),
                                  self.draft(2, asset_id='', stage=''))):
            with self.subTest(case=i):
                data['id']=f'CD-CLAIM-{i}'
                try:
                    doc = self.write('drafts', data)['article']
                except workflow.Rejected:
                    pass  # Earlier rejection at intake also satisfies this invariant.
                else:
                    self.reject('review', self.ref(doc))
                    self.reject('generate', self.ref(doc))
                self.assertNotIn(data['id'], self.visible())


if __name__ == '__main__':
    unittest.main()
