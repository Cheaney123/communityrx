"""Data check for CommunityRx (pass 1 of the 3-way check).

Checks every resource shown on the site, without going online:
  - every phone number written in the patient summary has a matching call button
  - every call button is a real 10-digit number (or 211 / 988 / a text line)
  - every link is https and parses
  - no staff-only wording reaches the patient text
  - no duplicate resources in a county; every county has at least one resource per core need
  - the built page (index.html) matches the data (run build_counties.py first)

Prints a report and exits 1 if anything needs attention.
Run:  python3 scripts/check_data.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / 'scripts' / 'build_counties.py').read_text().split('counties = sorted')[0]
src = src.replace("Path(__file__).resolve().parent.parent", repr(str(ROOT)).join(['Path(', ')']))
ns = {}
exec(src, ns)
DATA, STATE, phone_buttons, link_items = ns['DATA'], ns['STATE'], ns['all_buttons'], ns['link_items']

used_state = {i for _, ids in STATE for i in ids}
rows = DATA['county'] + [r for r in DATA['state'] if r['id'] in used_state]
problems = []

STAFF = re.compile(r'3-way|warm call|\bSW\b|\bZ\d\d\.\d|not verified|not confirmed|staff|refHow|@FNAME|\bPHI\b', re.I)
NUM = re.compile(r'(?<![\d-])(?:1-)?(\d{3})[-.\s](\d{3})[-.\s](\d{4})')

for r in rows:
    where = f"{r.get('county', 'Statewide')}: {r['name']}"
    summary = r.get('summary', '')
    if not summary.strip():
        problems.append((where, 'missing patient summary'))
    if STAFF.search(summary):
        problems.append((where, f"staff wording in summary: {STAFF.search(summary).group(0)!r}"))
    buttons = phone_buttons(r)
    tels = {h.split(',')[0] for _, h in buttons}
    for a, b, c in NUM.findall(summary):
        if f'tel:+1{a}{b}{c}' not in tels:
            problems.append((where, f'summary number {a}-{b}-{c} has no call button'))
    for text, h in buttons:
        if h.startswith('tel:+1') and not re.fullmatch(r'tel:\+1\d{10}(,\d+)?', h):
            problems.append((where, f'bad phone link {h}'))
    if not buttons and not link_items(r.get('links', [])) and 'member card' not in summary.lower() \
            and 'member id card' not in summary.lower():
        problems.append((where, 'no way to act: no phone and no link'))
    for label, url in link_items(r.get('links', [])):
        if not re.match(r'https://[^\s/]+\.[^\s]+', url):
            problems.append((where, f'bad link {url}'))

counties = sorted({r['county'] for r in DATA['county']})
for c in counties:
    names = [(r['name'], r['need']) for r in DATA['county'] if r['county'] == c]
    dup = {n for n, need in names if names.count((n, need)) > 1}
    for n in dup:
        problems.append((c, f'duplicate resource {n}'))
    needs = {r['need'] for r in DATA['county'] if r['county'] == c}
    for core in ('Food', 'Transportation', 'Behavioral health', 'Aging & caregiver info (AAA)'):
        if core not in needs:
            problems.append((c, f'no {core} resource'))

page = (ROOT / 'index.html').read_text()
for c in counties:
    slug = re.sub(r'[^a-z0-9]+', '-', c.lower()).strip('-')
    if f'id="{slug}"' not in page:
        problems.append((c, 'county missing from index.html (run build_counties.py)'))

print(f'Checked {len(rows)} resources across {len(counties)} counties plus statewide.')
if problems:
    print(f'{len(problems)} item(s) need attention:')
    for w, p in problems:
        print(f'  - {w}: {p}')
    sys.exit(1)
print('No problems found.')
