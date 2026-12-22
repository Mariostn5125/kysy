"""What left the server in the cloud runs: count masked questions that still contain a real name or code."""
import sys, json, re, pathlib, pymssql, unicodedata
import config as C
V = pathlib.Path(__file__).parent
fold = lambda s: ''.join(c for c in unicodedata.normalize('NFKD', str(s).lower()) if not unicodedata.combining(c))
sa = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user='sa', password=C.admin_password(), database=C.DB_NAME); c = sa.cursor()
names = set()
for sql in ("SELECT Name FROM Companies", "SELECT FullName FROM Users", "SELECT Name FROM Plants", "SELECT FullName FROM Contacts"):
    c.execute(sql); names.update(fold(r[0]) for r in c.fetchall())
c.execute("SELECT FullName FROM Users"); surn = {fold(r[0]).split()[-1] for r in c.fetchall()}
CODE = re.compile(r'P-\d{4}-\d{4}|(?:STD|A|N)-\d{6}|\d{6,8}-[A-Z]-\d{5}')
for f in sys.argv[1:]:
    d = json.loads((V / 'results' / f).read_text(encoding='utf-8')); sent = [x for x in d['rows'] if x.get('cloud_sent')]
    leaks = []
    for x in sent:
        m = x['cloud_sent']['question']; fm = fold(m); why = []
        if CODE.search(m): why.append('code')
        why += ['name:' + n for n in names if len(n) > 5 and n in fm]
        why += ['surname:' + w for w in re.findall(r'[a-z]+', fm) if w in surn]
        if x['kind'] == 'typo':
            orig = set(re.findall(r'[A-ZÅÄÖ][\w\-]+', x['question'])); left = [w for w in orig if w in m and fold(w) not in ('which', 'list', 'give', 'the')]
            why += ['misspelt:' + w for w in left if len(w) > 3 and not re.match(r'(Which|List|Give|What|How|Who|In|For)$', w)]
        if why: leaks.append((x['id'], x['kind'], m, why[:4]))
    print(f, 'questions sent to cloud:', len(sent), 'of', len(d['rows']), '| with a leaked name or code:', len(leaks))
    for l in leaks[:12]: print('   ', l)
