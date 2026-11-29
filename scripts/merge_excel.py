"""Merge David's later workbook (Clint_excel aug18, last saved Oct 2024) into data/spasm.json.

Usage: python3 scripts/merge_excel.py <workbook.xlsx> [--write]
Matches names by gender plus the name with spaces and punctuation removed, case ignored.
The workbook wins on descriptions, scores, common/unusual and spelling, except where
data/corrections.json records a decision Ian made (Preston unusual).
New names are added when they have a description and a full set of valid scores.
Names in the app but not in the workbook are kept.
"""
import json, os, re, sys, collections
import openpyxl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data', 'spasm.json')
BANDS = [(41, 60, 7), (38, 40, 8), (36, 37, 3), (34, 35, 2), (32, 33, 6), (30, 31, 9), (28, 29, 4), (25, 27, 1), (1, 24, 5)]
GENDER_FIX = {'Temperance': 'F', 'Jean': 'M', 'Nusque': 'M', 'Thelia': 'F'}  # gender cell blank or mistyped in the workbook
KEEP_CAT = set()  # Ian's earlier calls (Preston, Sanjeev) now go with Forebears and the workbook

def ennea(score):
    return next(t for lo, hi, t in BANDS if lo <= score <= hi)
def num(x):
    try: return int(float(str(x).strip()))
    except Exception: return None
def key(g, n):
    return g + ':' + re.sub(r'[^a-z]', '', n.lower())
def norm(s):
    return re.sub(r'\s+', ' ', s or '').strip()
def valid(t):
    return all(v is not None for v in t) and 1 <= t[0] <= 10 and all(1 <= v <= 5 for v in t[1:])

data = json.load(open(SRC, encoding='utf-8'))
app = {key(n['g'], n['n']): n for n in data['names']}
wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
rep = collections.defaultdict(list)
seen = set()
pending = {}
rows = [r for r in wb['Sheet1'].iter_rows(min_row=2, values_only=True)]
appnames = {(n['g'], n['n'].lower()) for n in data['names']}
def exact(r):
    g = str(r[2] or '').strip().upper()[:1] if r and r[0] else ''
    return 0 if r and r[0] and (g, re.sub(r'\s+', ' ', str(r[0])).strip().lower()) in appnames else 1
rows.sort(key=exact)
for r in rows:
    if not r or r[0] is None or not str(r[0]).strip(): continue
    name = re.sub(r'\s+', ' ', str(r[0])).strip().rstrip(':')
    g = str(r[2] or '').strip().upper()[:1]
    if g not in ('F', 'M'): g = GENDER_FIX.get(name, '')
    if g not in ('F', 'M'): rep['skipped: no gender'].append(name); continue
    d = (str(r[1]).strip() if r[1] else '')
    c = str(r[3] or '').strip().lower()[:1]
    t = [num(x) for x in r[4:14]]
    k = key(g, name)
    if k in seen: rep['skipped: duplicate row'].append(f'{name} ({g})'); continue
    seen.add(k)
    if k in app:
        n = app[k]; label = f"{name} ({g})"
        # take the workbook's spelling only when it just puts back spaces or apostrophes the app lost
        if name != n['n'] and re.sub(r"[ '’]", '', name) == n['n'] and not re.search(r"[.'’]$", name):
            rep['spelling'].append(f"{n['n']} -> {name}"); n['n'] = name
        if d and norm(d) != norm(n['d']): rep['description'].append(label); n['d'] = d
        if valid(t) and t != n['t']:
            rep['scores'].append(label); n['t'] = t; n['e'] = ennea(sum(t)); n['s'] = t[3]
        elif not valid(t) and any(v is not None for v in t) and t != n['t']: rep['scores not used (out of range or blank)'].append(label)
        if c in ('a', 'z') and c != n['c'] and (g, re.sub(r'[^a-z]', '', name.lower())) not in KEEP_CAT:
            rep['common/unusual'].append(f"{label} {n['c']} -> {c}"); n['c'] = c
    else:
        if not d:
            if valid(t): pending[k] = {'t': t, 'c': c if c in ('a', 'z') else 'z'}
            rep['new, no description in workbook'].append(f'{name} ({g})'); continue
        if not valid(t): rep['new, skipped: scores missing or out of range'].append(f'{name} ({g}) {t}'); continue
        n = {'n': name, 'g': g, 'd': d, 'c': c if c in ('a', 'z') else 'z', 'e': ennea(sum(t)), 's': t[3], 't': t}
        data['names'].append(n); app[k] = n; rep['new'].append(f'{name} ({g})')
# gap fills: guessed descriptions and fixed scores, kept in data/gapfills.json
GAPS = json.load(open(os.path.join(ROOT, 'data', 'gapfills.json'), encoding='utf-8'))
for gk, fix in GAPS.items():
    if gk.startswith('_'): continue
    g, nm = gk.split(':', 1)
    n = app.get(key(g, nm))
    if n is None and 'description' in fix:
        t = pending.get(key(g, nm))
        if t:
            n = {'n': nm, 'g': g, 'd': fix['description'], 'c': fix.get('category', t['c']), 'e': ennea(sum(t['t'])), 's': t['t'][3], 't': t['t']}
            data['names'].append(n); app[key(g, nm)] = n; rep['new, description guessed'].append(f'{nm} ({g})')
        continue
    if n is None: continue
    if 'description' in fix and not n['d'].strip(): n['d'] = fix['description']; rep['description guessed'].append(f'{nm} ({g})')
    if 'category' in fix and n['c'] != fix['category']: n['c'] = fix['category']; rep['common/unusual set by Ian'].append(f'{nm} ({g})')
    if 'traits' in fix and n['t'] != fix['traits']:
        n['t'] = list(fix['traits']); n['e'] = ennea(sum(n['t'])); n['s'] = n['t'][3]; rep['scores fixed'].append(f'{nm} ({g})')
# common/unusual from Forebears, per name across both genders
FB = json.load(open(os.path.join(ROOT, 'data', 'forebears.json'), encoding='utf-8'))['names']
for n in data['names']:
    t = FB.get(n['n'])
    if t and n['c'] != t: n['c'] = t; rep['common/unusual from Forebears'].append(f"{n['n']} ({n['g']}) -> {t}")
rep['in app, not in workbook (kept)'] = [f"{n['n']} ({n['g']})" for k, n in app.items() if k not in seen]
for k, v in rep.items(): print(f'{k}: {len(v)}')
json.dump(rep, open('/tmp/merge_report.json', 'w'), ensure_ascii=False, indent=1)
if '--write' in sys.argv:
    json.dump(data, open(SRC, 'w', encoding='utf-8'), ensure_ascii=False)
    print('written', len(data['names']), 'names')
