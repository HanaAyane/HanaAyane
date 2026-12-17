"""One SVG for the public repositories of HanaAyane. Requires Python 3.9+."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
import calendar
import json
import os
import time

OWNER = 'HanaAyane'
OUT = Path(__file__).resolve().parents[1] / 'assets' / 'readme' / 'garden.svg'
UTC = timezone.utc
PER_PAGE = 100


def first(today):
    return today - timedelta(days=25 * 7 + today.weekday())


def api(path, **params):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'HanaAyane-garden'}
    if os.getenv('GH_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GH_TOKEN']
    url = 'https://api.github.com/' + path + '?' + urlencode(params)
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers=headers), timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            message = exc.read(2048).decode('utf-8', 'replace')
            if exc.code == 409 and path.endswith('/commits') and 'repository is empty' in message.lower():
                return []
            if attempt == 3 or exc.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f'{path} failed with HTTP {exc.code}') from exc
            delay = exc.headers.get('Retry-After', '')
            time.sleep(int(delay) if delay.isdecimal() else 2**(attempt+1))
        except (TimeoutError, URLError):
            if attempt == 3:
                raise
            time.sleep(2**(attempt+1))


def pages(get, path, **params):
    page, last = 1, None
    while True:
        rows = get(path, page=page, per_page=PER_PAGE, **params)
        if not isinstance(rows, list):
            raise ValueError('Expected a list from ' + path)
        if not rows:
            break
        first_id = rows[0].get('sha') or rows[0]['id']
        if first_id == last:
            raise ValueError('Pagination loop in ' + path)
        yield from rows
        if len(rows) < PER_PAGE:
            break
        last, page = first_id, page+1


def collect(today, get=api):
    owner = OWNER.casefold()
    start = first(today)
    repos = {}
    for repo in pages(get, f'users/{OWNER}/repos', type='owner', sort='full_name', direction='asc'):
        if (repo['owner']['login'].casefold() == owner and repo['private'] is False
                and repo.get('visibility', 'public') == 'public'):
            repos[repo['id']] = repo['name']
    if not repos:
        raise RuntimeError('No public repositories returned. Keeping the existing heatmap.')
    seen, counts = set(), Counter()
    for name in sorted(repos.values()):
        # The commits endpoint uses the default branch when sha is omitted.
        # Filter on the resolved account, not the Git author display name.
        path = f'repos/{OWNER}/{quote(name, safe="")}/commits'
        for row in pages(get, path, since=f'{start}T00:00:00Z', until=f'{today}T23:59:59Z'):
            if (row.get('author') or {}).get('login', '').casefold() != owner:
                continue
            sha = row['sha']
            if sha in seen:
                continue
            timestamp = row['commit']['committer']['date']
            day = datetime.fromisoformat(timestamp.replace('Z', '+00:00')).astimezone(UTC).date()
            if start <= day <= today:
                seen.add(sha)
                counts[day] += 1
    return counts, len(repos)


STYLE = """
.bg{fill:#fff6f6;stroke:#eed2da}
.main{fill:#563044}.metric{fill:#9a3459}.note{fill:#805467}.rule{stroke:#edcfd9}
.dot{fill:#e7c5ce}.f1{fill:#f0aabd}.f2{fill:#e27295}.f3{fill:#bf406f}.f4{fill:#842449}
.core{fill:#ffe8b7}
@media (prefers-color-scheme: dark){
.bg{fill:#261d29;stroke:#594050}
.main{fill:#fce7ed}.metric{fill:#ffb9ca}.note{fill:#d8bccc}.rule{stroke:#533b4a}
.dot{fill:#614150}.f1{fill:#b3567f}.f2{fill:#e579a2}.f3{fill:#ffaaac}.f4{fill:#ffe2da}
.core{fill:#6c304a}
}
"""
FLOWER = ''.join(f'<path transform="rotate({a})" d="M0 -.55 C-1.65 -1.6 -4.3 -5.15 -2.83 -8.35 Q-2.04 -9.64 -.92 -9.65 L0 -8.1 L1.28 -9.8 Q3 -9.7 3.36 -7.75 C4.18 -5.34 1.54 -1.27 0 -.55Z"/>' for a in range(0, 360, 72))


def marker(x, y, level, angle=0):
    if level == 0:
        return f'<circle class="dot" cx="{x}" cy="{y}" r="4.1"/>'
    size = (0, 1.34, 1.49, 1.61, 1.72)[level]
    return (f'<g transform="translate({x} {y}) rotate({angle}) scale({size})" class="f{level}">'
            '<use xlink:href="#sakura"/><circle r="1.43" class="core"/></g>')


def render(counts, today, nrepos):
    start = first(today)
    data = {day:n for day,n in counts.items() if start <= day <= today and n > 0}
    total, active = sum(data.values()), len(data)
    header = f'{OWNER} · {total} commits · {active} active days · {nrepos} public repositories'
    foot = f'{start:%Y.%m.%d} – {today:%Y.%m.%d}  UTC'
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" role="img" aria-labelledby="title desc" width="1200" height="470" viewBox="0 0 1200 470">',
        f'<title id="title">{header}</title>',
        f'<desc id="desc">{foot}. Daily commits authored by the GitHub account {OWNER} on the default branches of its public repositories. Distinct SHAs, UTC commit dates. Each column is one week from Monday to Sunday.</desc>',
        f'<style>{STYLE}</style>', f'<defs><g id="sakura">{FLOWER}</g></defs>',
        '<rect x="1" y="1" width="1198" height="468" rx="24" stroke-width="2" class="bg"/>',
        '<g font-family="Arial,Helvetica,sans-serif">',
        '<path d="M44 98 H1156 M44 393 H1156 M410 32 V73 M815 32 V73" class="rule" fill="none" stroke-width="1.5"/>',
    ]
    def txt(x, y, text, size, cls='note', extra=''):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" class="{cls}" {extra}>{text}</text>')

    for x, value, label in [(177,total,'commit' if total==1 else 'commits'),
                            (551,active,'active day' if active==1 else 'active days'),
                            (937,nrepos,'public repo' if nrepos==1 else 'public repos')]:
        txt(x, 71, value, min(62, 204//len(str(value))), 'metric', 'text-anchor="end" font-family="Georgia,Times New Roman,serif"')
        txt(x+17, 64, label, 32, 'main')
    x0, dx, y0, dy = 110, 41.25, 162, 33.5
    for d, name in enumerate(('Mon','Tue','Wed','Thu','Fri','Sat','Sun')):
        if d % 2 == 0:
            txt(38, y0+d*dy+7, name, 21)
    last = -5
    for col in range(26):
        day = start+timedelta(weeks=col)
        next_week = day + timedelta(days=7)
        x = x0+dx*col
        if col == 0 or day.day <= 7:
            if col-last > 1 and (col or next_week.month == day.month):
                txt(x, 131, calendar.month_abbr[day.month], 23, 'note', 'text-anchor="middle"')
                last = col
        for row in range(7):
            stamp = day+timedelta(days=row)
            if stamp > today:
                continue
            n = data.get(stamp,0)
            level = min(n.bit_length(),4)
            label = f'{stamp} · {n}'
            out.append(f'<g data-day="{stamp}" data-count="{n}"><title>{label}</title>'
                       +marker(x,y0+row*dy,level,(row*5+col*11)%72)+'</g>')
    txt(42, 440, foot, 23, 'note', 'font-family="Menlo,Consolas,monospace"')
    for i, (x,label) in enumerate([(733,'0'),(805,'1'),(886,'2–3'),(987,'4–7'),(1090,'8+')]):
        out.append(marker(x,432,i))
        txt(x+23, 440, label, 22)
    return '\n'.join(out+['</g>','</svg>',''])


def write_garden(today, get=api, dest=OUT):
    counts, nrepos = collect(today, get)
    source = render(counts, today, nrepos)
    ET.fromstring(source)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_suffix('.svg.tmp')
    temporary.write_text(source, encoding='utf-8')
    temporary.replace(dest)
    print(f'{nrepos} public repositories, {sum(counts.values())} commits, {len(counts)} active days')


if __name__ == '__main__':
    write_garden(datetime.now(UTC).date())
