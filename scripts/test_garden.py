import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import date, timedelta
from xml.etree import ElementTree as ET
import garden as g


class GardenTests(unittest.TestCase):
    today = date(2026, 12, 17)

    def test_authorship_forks_empty_repos_and_pagination(self):
        repos = [dict(id=i, name='repo'+str(i), owner={'login':'HanaAyane'}, private=i not in (0, 100, 101),
                      fork=(i==100), archived=(i==100)) for i in range(102)]
        repos.append(dict(id=102, name='other', owner={'login':'other'}, private=False))
        def item(sha, login=g.OWNER, day='2026-12-12T03:00:00Z'):
            return {'sha':str(sha), 'author':{'login':login} if login else None,
                    'commit':{'author':{'name':g.OWNER}, 'committer':{'date':day}}}
        sets = {'users/HanaAyane/repos':repos,
                'repos/HanaAyane/repo0/commits':[item(k) for k in range(101)],
                'repos/HanaAyane/repo100/commits':[item(3), item(102,'other'),item(103,None),
                    item(104,'github-actions[bot]'),item(105,'hanaayane'),item(106,day='2026-12-18T03:00:00Z'),
                    item(107, day='2026-06-22T00:00:00Z'),item(108,day='2026-06-21T23:59:59Z')],
                'repos/HanaAyane/repo101/commits':[]}
        def fetch(route, page, per_page, **kw):
            return sets[route][(page-1)*per_page:page*per_page]
        result, n=g.collect(self.today, fetch)
        self.assertEqual(n,3)
        self.assertEqual(result,{date(2026,12,12):102,date(2026,6,22):1})

    def test_failed_fetch_leaves_previous_file(self):
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)/'garden.svg'
            dest.write_text('previous')
            with self.assertRaises(RuntimeError):
                g.write_garden(self.today,lambda *a,**kw:[],dest)
            self.assertEqual(dest.read_text(),'previous')

    def test_continuous_rolling_weeks(self):
        for offset in [0,1,2,3,4,5,6,15,62,365,730]:
            day=self.today+timedelta(days=offset)
            root=ET.fromstring(g.render({},day,18))
            days=[i.get('data-day') for i in root.iter() if i.get('data-day')]
            self.assertEqual(len(days),176+day.weekday())
            self.assertEqual(days[-1],day.isoformat())
            self.assertEqual(days[0],g.first(day).isoformat())
            self.assertEqual(len(set(days)),len(days))


if __name__ == '__main__':
    unittest.main()
