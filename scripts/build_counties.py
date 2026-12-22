"""Build the county and statewide resource lists in index.html.

Source: data/sdoh_resources.json, a copy of data/resources.json from the
SDOHresources staff app (github.com/Cheaney123/SDOHresources).

Only patient-facing fields are used: name, phone, summary, links and the
Medi-Cal tag. Staff fields (who, how, refHow, notes, zcodes, source, flag)
never reach this page.

Run:  python3 scripts/build_counties.py
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / 'data' / 'sdoh_resources.json').read_text())
PAGE = ROOT / 'index.html'

# Counties added here before they reach the staff app (see data/extra_counties.json).
EXTRA = ROOT / 'data' / 'extra_counties.json'
if EXTRA.exists():
    extra = json.loads(EXTRA.read_text())['county']
    have = {r['county'] for r in DATA['county']}
    DATA['county'] += [r for r in extra if r['county'] not in have]

# Patient-facing group names, in the order patients see them.
GROUPS = [
    ('Aging & caregiver info (AAA)', 'Services for older adults'),
    ('Food', 'Food and meals'),
    ('Transportation', 'Rides'),
    ('Caregiver (strain, lack of support)', 'Help at home and for caregivers'),
    ('Utilities', 'Bills and utilities'),
    ('Behavioral health', 'Emotional health'),
    ('Housing & legal', 'Housing and legal help'),
]

# Statewide lines that suit patients and families. 911/988 sit in the crisis
# bar; APS, the ombudsman line, the pharmacy referral and plan-specific ride
# lists are staff tools and stay in the staff app.
STATE = [
    ('Help finding any service', ['s16', 's7']),
    ('Medicare and coverage', ['s8', 's10', 's18', 's30', 's19']),
    ('Medicine costs', ['s9']),
    ('Food and meals', ['s35', 's17']),
    ('Bills and phone service', ['s22', 's12', 's13', 's14']),
    ('Someone to talk to', ['s6', 's23', 's21']),
    ('Support for caregivers', ['s31', 's32', 's24']),
]

PHONE_RE = re.compile(
    r'(?<![\d-])(?:1-)?(\d{3})[-.\s](\d{3})[-.\s](\d{4})'
    r'(?:,?\s*(?:ext\.?|x)\s*(\d+))?', re.I)


def esc(s):
    return html.escape(s, quote=True)


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def tel(a, b, c, ext=None):
    t = f'tel:+1{a}{b}{c}'
    return t + (f',{ext}' if ext else '')


def phone_buttons(field):
    """Turn a phone field into call buttons with short labels."""
    out = []
    if not field:
        return out
    f = field.strip()
    if re.fullmatch(r'2-1-1.*', f) or f == '211':
        out.append(('Call 211', 'tel:211'))
    m = re.search(r'text (?:your ZIP code|HOME) to (\d+)', f, re.I)
    if m:
        word = 'HOME' if 'HOME' in f else 'your ZIP code'
        out.append((f'Text {word} to {m.group(1)}', f'sms:{m.group(1)}'))
    # Split into clauses so each number keeps its own label.
    clauses = re.split(r';|\.\s+(?=[A-Z])|\bor\b|,(?=\s*(?:toll-free|main line|or)\b)', f)
    prefix = ''
    for cl in clauses:
        cl = cl.strip()
        hp = re.match(r'^(Ride scheduling|Member services):\s*', cl)
        if hp:
            prefix = 'Rides' if hp.group(1) == 'Ride scheduling' else 'Member services'
            cl = cl[hp.end():]
        for pm in PHONE_RE.finditer(cl):
            a, b, c, ext = pm.groups()
            num = f'{a}-{b}-{c}' + (f' ext. {ext}' if ext else '')
            raw_before = cl[:pm.start()]
            kw = re.search(r'(toll-free|main line)\s*$', raw_before.strip(' :(-,'), re.I)
            before = raw_before.strip(' :(-,')
            before = re.sub(r'^(toll-free|main line|call)\s*', '', before, flags=re.I).strip(' :(')
            un = re.search(r'\(([^()]*?):?\s*$', raw_before)
            before = un.group(1).strip() if un else re.sub(r'\(.*$', '', before).strip()
            before = re.sub(r'^after hours,\s*', 'After hours, ', before)
            label = ''
            if kw:
                label = kw.group(1).capitalize()
            elif before and len(before) <= 70 and not re.search(r'\d{3}-\d{4}', before):
                label = before[0].upper() + before[1:]
            # Short note right after the number, e.g. "(CalFresh help)" or "to book rides".
            after = cl[pm.end():]
            am = re.match(r'\s*\(?\s*([A-Za-z][^();,:\d]{2,28}?)\s*(?=\)|;|$)', after)
            note = ''
            if am and not label:
                note = am.group(1).strip()
                if re.match(r'(Monday|M\u2013F|24/7|option)', note):
                    note = ''
            if prefix and label:
                label = f'{label} {prefix.lower()}' if prefix == 'Rides' else f'{label} member services'
            elif prefix:
                label = prefix
            if label:
                text = f'{label} {num}' if ':' in label else f'{label}: {num}'
            elif note:
                text = f'{note[0].upper()}{note[1:]}: {num}'
            else:
                text = f'Call {num}'
            href = tel(a, b, c, ext)
            if href not in [h for _, h in out]:
                out.append((text, href))
    return out


def link_items(links):
    out = []
    for l in links:
        m = re.match(r'^\[(.+?)\]\((https?://[^)]+)\)$', l.strip())
        if m:
            label, url = m.groups()
        else:
            m = re.match(r'^(.*?):\s*(https?://\S+)$', l.strip())
            if m and m.group(1):
                label, url = m.groups()
            else:
                url = l.strip()
                label = 'Visit website'
        url = url.replace('http://', 'https://', 1)
        if not url.startswith('https://'):
            continue
        out.append((label, url))
    return out


def all_buttons(r):
    """Phone-field buttons, plus any number the patient summary mentions."""
    out = phone_buttons(r.get('phone', ''))
    have = {h.split(',')[0] for _, h in out}
    for pm in PHONE_RE.finditer(r.get('summary', '')):
        a, b, c, ext = pm.groups()
        if f'tel:+1{a}{b}{c}' not in have:
            out.append((f'Call {a}-{b}-{c}' + (f' ext. {ext}' if ext else ''), tel(a, b, c, ext)))
            have.add(f'tel:+1{a}{b}{c}')
    return out


def card(r):
    acts = ''.join(f'<a class="act" href="{esc(h)}">{esc(t)}</a>' for t, h in all_buttons(r))
    acts += ''.join(f'<a class="act web" href="{esc(u)}" target="_blank" rel="noopener">'
                    f'{esc("Visit website" if t.strip().lower() == r["name"].strip().lower() else t)}</a>'
                    for t, u in link_items(r.get('links', [])))
    tag = '<span class="tag">For people with Medi-Cal</span>' if r.get('medi') == 'Yes' else ''
    return (f'<li><h4>{esc(r["name"])}</h4>{tag}<p>{esc(r["summary"])}</p>'
            f'<div class="acts">{acts}</div></li>')


def group_html(title, items, level='h4g'):
    return (f'<div class="grp"><h3>{esc(title)}</h3><ul class="res">'
            + ''.join(card(r) for r in items) + '</ul></div>')


counties = sorted({r['county'] for r in DATA['county']})
by_county = {c: [r for r in DATA['county'] if r['county'] == c] for c in counties}
known = {n for n, _ in GROUPS}
for r in DATA['county']:
    assert r['need'] in known, r['need']
    assert r.get('summary'), r['name']

buttons = ''.join(
    f'<a class="cbtn" href="#{slug(c)}" data-county="{slug(c)}">{esc(c)}</a>' for c in counties)

panels = ''
for c in counties:
    rs = by_county[c]
    body = ''
    for need, title in GROUPS:
        items = [r for r in rs if r['need'] == need]
        if items:
            body += group_html(title, items)
    panels += (f'<div class="panel" id="{slug(c)}" tabindex="-1">'
               f'<div class="phead"><h3 class="pname">{esc(c)} County</h3>'
               f'<div class="ptools"><button type="button" class="tool print">Print this list</button>'
               f'<a class="tool" href="#counties">Change county</a></div></div>'
               f'{body}</div>')

state_by_id = {r['id']: r for r in DATA['state']}
state_html = ''
for title, ids in STATE:
    state_html += group_html(title, [state_by_id[i] for i in ids])

dates = [r.get('updated') or r.get('verified') or '' for r in DATA['county'] + DATA['state']]
last = max(d for d in dates if d)
months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December']
y, m, _ = last.split('-')
checked = f'{months[int(m) - 1]} {y}'

section = f'''  <!-- County -->
  <div class="narrow">
    <section class="county" id="counties">
      <h2>Click your county</h2>
      <p>Select your county below for a list of resources in your area</p>
      <nav class="cgrid" aria-label="Choose your county">{buttons}</nav>
      <div class="panels" aria-live="polite">{panels}</div>
      <p class="note">Information last checked {checked}. Phone numbers and programs can change. If a number does not work, call 211.</p>
    </section>
    <section class="anywhere" id="statewide">
      <h2>Help anywhere in California</h2>
      <p>These free lines serve every county.</p>
      {state_html}
    </section>
  </div>

'''

s = PAGE.read_text()
i = s.index('  <!-- County -->')
j = s.index('  <!-- Crisis bar -->')
s = s[:i] + section + s[j:]

CSS = '''  /* COUNTY-CSS-START */
  .cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:20px}
  .cbtn{display:flex;align-items:center;justify-content:center;text-align:center;min-height:48px;padding:8px 12px;border-radius:24px;background:var(--teal-800);color:#fff;font-family:var(--sora);font-weight:700;font-size:16px;text-decoration:none;line-height:1.2}
  .cbtn:hover{background:var(--teal-700)}
  .cbtn[aria-current="true"]{background:var(--aqua);color:var(--teal-900)}
  .cbtn:focus-visible,.act:focus-visible,.tool:focus-visible,a:focus-visible{outline:3px solid #f0b400;outline-offset:2px}
  .panels{margin-top:24px}
  .js .panel{display:none}
  .js .panel.open{display:block}
  .panel{border-top:3px solid var(--teal-800);padding-top:8px;margin-bottom:24px}
  .panel:focus{outline:none}
  .phead{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin:16px 0 4px}
  .pname{font-family:var(--sora);font-weight:800;color:var(--teal-800);font-size:30px;line-height:1.25;margin:0}
  .ptools{display:flex;gap:8px;flex-wrap:wrap}
  .tool{font:700 15px var(--roboto);color:var(--teal-800);background:var(--mist);border:0;border-radius:20px;padding:10px 16px;min-height:44px;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
  .tool:hover{background:var(--aqua-50)}
  .grp h3{font-family:var(--sora);font-weight:700;color:var(--teal-800);font-size:21px;margin:26px 0 10px}
  ul.res{list-style:none;margin:0;padding:0}
  ul.res li{background:#fff;border:1px solid #cfe3e2;border-radius:9px;padding:16px 20px;margin-bottom:12px}
  ul.res h4{font-size:19px;line-height:1.35;margin:0 0 4px;color:var(--ink)}
  .tag{display:inline-block;font-size:14px;font-weight:700;color:var(--teal-900);background:var(--aqua-50);border-radius:12px;padding:2px 10px;margin:2px 0 6px}
  main ul.res p{font-size:18px;line-height:27px;margin:0 0 10px}
  .acts{display:flex;flex-wrap:wrap;gap:10px}
  .act{display:inline-flex;align-items:center;min-height:44px;padding:8px 18px;border-radius:24px;background:var(--teal-800);color:#fff;font-weight:700;font-size:17px;text-decoration:none;line-height:1.25}
  .act:hover{background:var(--teal-700)}
  .act.web{background:var(--mist);color:var(--teal-800)}
  .act.web:hover{background:var(--aqua-50)}
  .note{font-size:17px!important;line-height:26px!important;color:#3d5150}
  .anywhere{margin-top:24px}
  .anywhere>h2{margin-top:56px}
  @media (max-width:560px){.cgrid{grid-template-columns:1fr 1fr}.act{width:100%}.pname{font-size:26px}}
  @media print{
    .utility,nav.primary,header.main,.hero-bg,.curves,.ft-btn,footer,.related,.cgrid,.ptools,.crisis,#main>.narrow>section:not(.county),.anywhere{display:none!important}
    .county>h2,.county>p:not(.note){display:none}
    .js .panel{display:none!important}.js .panel.open{display:block!important}
    .act{background:none!important;color:#000!important;padding:0 12px 0 0;min-height:0}
    .act.web{display:none}
    ul.res li{break-inside:avoid}
  }
  /* COUNTY-CSS-END */
'''
if '/* COUNTY-CSS-START */' in s:
    a = s.index('  /* COUNTY-CSS-START */')
    b = s.index('/* COUNTY-CSS-END */') + len('/* COUNTY-CSS-END */\n')
else:
    raise SystemExit('COUNTY-CSS markers missing from index.html; not touching the styles.')
s = s[:a] + CSS + s[b:]

JS = '''<script>
(function(){
  document.documentElement.classList.add('js');
  var btns = [].slice.call(document.querySelectorAll('.cbtn'));
  function show(id, scroll){
    var p = id && document.getElementById(id);
    if (!p || !p.classList.contains('panel')) return false;
    [].forEach.call(document.querySelectorAll('.panel'), function(x){ x.classList.toggle('open', x === p); });
    btns.forEach(function(b){ b.setAttribute('aria-current', b.dataset.county === id ? 'true' : 'false'); });
    if (scroll){ p.scrollIntoView({behavior:'smooth', block:'start'}); p.focus({preventScroll:true}); }
    return true;
  }
  btns.forEach(function(b){
    b.addEventListener('click', function(e){
      e.preventDefault();
      show(b.dataset.county, true);
      if (history.replaceState) history.replaceState(null, '', '#' + b.dataset.county);
    });
  });
  [].forEach.call(document.querySelectorAll('.tool.print'), function(b){
    b.addEventListener('click', function(){ try { window.print(); } catch(e) {} });
  });
  function fromHash(){
    var h = location.hash.replace('#','');
    if (h && show(h, false)) setTimeout(function(){ document.getElementById(h).scrollIntoView(); }, 50);
  }
  window.addEventListener('hashchange', fromHash);
  fromHash();
})();
</script>'''
a = s.index('<script>\n(function(){')
b = s.index('</script>', a) + len('</script>')
s = s[:a] + JS + s[b:]

PAGE.write_text(s)
print(f'{len(counties)} counties, {len(DATA["county"])} county resources, '
      f'{sum(len(v) for _, v in STATE)} statewide; checked {checked}')
