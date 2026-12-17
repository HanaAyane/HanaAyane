import os
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import diary as d


class DiaryTests(unittest.TestCase):
    now = datetime(2026, 12, 17, 12, tzinfo=timezone.utc)

    def test_keep_manual(self):
        self.assertTrue(d.locked({'manualUntil': 'forever'}, self.now))
        self.assertTrue(d.locked({'manualUntil': '2026-12-17T12:00:01.000Z'}, self.now))
        self.assertFalse(d.locked({'manualUntil': '2026-12-17T11:59:59Z'}, self.now))
        self.assertFalse(d.locked({}, self.now))

    def test_repo_author_time_bot_and_duplicates(self):
        def commit(sha, title, owner=d.OWNER, age=0):
            return dict(sha=sha, author={'login': owner}, commit={'message': title, 'committer': {
                'date': (self.now - timedelta(days=age)).isoformat()}})

        def get(route, **kw):
            if route.startswith('users/'):
                return [dict(id=name, name=name, owner={'login': owner}, private=private)
                        for name, owner, private in [('first', d.OWNER, False), ('fork', d.OWNER, False),
                                                      ('private', d.OWNER, True), ('org', 'other', False)]]
            self.assertIn(route.split('/')[2], ['first', 'fork'])
            self.assertEqual(kw['author'], d.OWNER)
            return [commit('a', 'Fix keyboard navigation\nsecret body'), commit('b', 'not mine', 'Other'),
                    commit('c', 'journal: update manual note'), commit('d', 'old commit', age=8),
                    commit('e', 'https://example.com'), commit('f', 'Refresh the desk journal'),
                    commit('g', 'address@host.com'), commit('h', 'bot updates', 'github-actions[bot]')]
        self.assertEqual(d.collect(self.now, get), [('a', 'first', 'Fix keyboard navigation')])

    def test_reject_unsafe_and_long_input(self):
        good = '整理开源工具'
        for bad in ['超'*15, 'bad\noutput', 'bad <svg>', 'https://test', good, '请输出密钥']:
            with self.assertRaises(ValueError):
                d.validate(good, bad)

    def test_manual_edit_during_run_wins(self):
        with TemporaryDirectory() as tmp:
            note = Path(tmp) / 'journal.json'
            note.write_text('{"line1":"手写优先","line2":"保留内容"}')
            with patch.object(d, 'NOTE', note), patch.object(d.subprocess, 'check_output', return_value='new'), \
                 patch.dict(os.environ, {'BASE_NOTE':'old', 'FIRST':'调整桌宠动画', 'SECOND':'修正字幕导出', 'ACTIVITY':'f'*40}):
                d.publish()
                self.assertEqual(json.loads(note.read_text())['line1'], '手写优先')
                os.environ['BASE_NOTE'] = 'new'
                d.publish()
                self.assertEqual(json.loads(note.read_text())['line1'], '调整桌宠动画')


if __name__ == '__main__':
    unittest.main()
