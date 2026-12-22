"""Offline check of the masking: no cloud call. For every question, mask it and look for real names, places or codes left in the text.
usage: masktest.py [old|new]"""
import sys, json, re, pathlib, collections, pymssql
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import ladder as L, config as C
V = pathlib.Path(__file__).parent; which = sys.argv[1] if len(sys.argv) > 1 else 'old'
if which == 'new':
    import maskfix; maskfn = maskfix.mask2
else: maskfn = L.mask
fold = L.fold; tok = lambda s: re.findall(r'[a-z0-9]+', fold(s))
sa = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user='sa', password=C.admin_password(), database=C.DB_NAME); c = sa.cursor()
def col(sql): c.execute(sql); return [r[0] for r in c.fetchall() if r[0]]
people = col("SELECT FullName FROM Users") + col("SELECT FullName FROM Contacts"); orgs = col("SELECT Name FROM Companies") + col("SELECT Name FROM Plants")
cities = col("SELECT DISTINCT City FROM Companies") + col("SELECT DISTINCT City FROM Plants")
general = set()
for sql in ("SELECT Name FROM DocumentTypes", "SELECT Name FROM Disciplines", "SELECT Name FROM Tags", "SELECT Name FROM InfoFields", "SELECT Name FROM Departments", "SELECT DISTINCT Industry FROM Companies", "SELECT DISTINCT Country FROM Companies",
            "SELECT DISTINCT Category FROM Items", "SELECT DISTINCT Material FROM Items", "SELECT DISTINCT JobTitle FROM Users", "SELECT Name FROM WorkflowPhases", "SELECT Name FROM SecurityClasses", "SELECT DISTINCT Role FROM ProjectMembers"):
    for v in col(sql): general.update(tok(v))
general |= set(tok(' '.join(L.STOP)))
ptok = {t for n in people for t in tok(n) if len(t) >= 4} - general
ctok = {t for n in cities for t in tok(n) if len(t) >= 4} - general
freq = collections.Counter(t for n in orgs for t in set(tok(n)))
otok = {t for t, k in freq.items() if len(t) >= 4 and k < 15} - general
ofull = {fold(n) for n in orgs}
CODE = re.compile(r'P-\d{4}-\d{4}|(?:STD|A|N)-\d{6}|\d{6,8}-[A-Z]-\d{5}')
linker = L.Linker(); qs = []
for f in ('questions2.json', 'questions_fresh.json'):
    if (V / f).exists(): qs += json.loads((V / f).read_text(encoding='utf-8'))
leaks = []; n = 0; masked_any = 0
for q in qs:
    links = linker.link(q['question'], q['uid']); m, table = maskfn(q['question'], links); n += 1; masked_any += bool(table)
    plain = re.sub(r'\[\[V\d+\]\]', ' ', m); fm = fold(plain); words = set(tok(plain)); why = []
    if CODE.search(plain): why.append('code')
    why += ['person:' + w for w in words & ptok]; why += ['place:' + w for w in words & ctok]; why += ['org-word:' + w for w in words & otok]
    why += ['org:' + o for o in ofull if len(o) > 6 and o in fm][:2]
    if re.search(r'(?i)(?<![\w])(oyj|oy|gmbh|sp\.\s*z|o\u00fc|b\.\s*v\.|ab)(?![\w])', plain): why.append('legal-form left')
    if re.search(r'\[\[V\d+\]\]\s+\w+\s+(?i:sp\.|oy|ab|gmbh)', m): why.append('name-tail')
    if why: leaks.append((q['id'], q['kind'], m, sorted(set(why))[:5]))
kinds = collections.Counter(w.split(':')[0] for l in leaks for w in l[3])
print(which, 'questions', n, 'with at least one placeholder', masked_any, '| questions with something left', len(leaks), dict(kinds))
for l in leaks[:int(sys.argv[2]) if len(sys.argv) > 2 else 25]: print('  ', l[0], l[1], '|', l[2][:110].encode('ascii', 'replace').decode(), '|', l[3])
(V / 'results' / ('masktest_%s.json' % which)).write_text(json.dumps(dict(n=n, leaks=leaks), ensure_ascii=False))
