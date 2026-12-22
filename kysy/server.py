"""Search service and screens. usage: server.py [--host 127.0.0.1] [--port 8095]"""
import sys, os, re, json, time, uuid, pathlib, threading, subprocess, statistics, datetime as dt
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import requests, dbx, ladder as L, config as C
import ladder2   # ladder v2: plural matching, coverage check, masking v2 (see ladder2.py)
V = pathlib.Path(__file__).parent
opt = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
LINKER = ladder2.Linker2()
ask = json.loads((V / 'askers.json').read_text())
_, urows, _ = dbx.run(1, 'SELECT u.UserID, u.FullName, u.JobTitle, u.ClearanceLevel, sc.Name FROM s.Users u JOIN s.SecurityClasses sc ON sc.ClassLevel = u.ClearanceLevel WHERE u.UserID IN (%s)' % ','.join(str(x) for x in set(ask['askers'] + [ask['low']])))
USERS = sorted([dict(id=r[0], name=r[1], title=r[2], clearance=r[4], visible=ask['visible'].get(str(r[0]))) for r in urows], key=lambda u: -(u['visible'] or 0))
UNAME = {u['id']: u['name'] for u in USERS}
RES = V / 'results'; RES.mkdir(exist_ok=True)
LOG = RES / opt('--log', 'server_log.jsonl'); FB = RES / opt('--fb', 'feedback.jsonl'); UI_FILE = opt('--ui', 'ui.html'); SAVED = V / 'saved.json'
_wl = threading.Lock(); ANSWERS = {}
NUM = re.compile(r'^[\w\-]{3,40}$')
FONT = re.compile(r'/fonts/[\w\-]+\.woff2')
def jl(p):
    out = []
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            try: out.append(json.loads(line))
            except Exception: pass
    return out
def append(p, d):
    with _wl:
        with open(p, 'a', encoding='utf-8') as f: f.write(json.dumps(d, ensure_ascii=False) + '\n')
HANDLED = RES / opt('--handled', 'handled.json')
def handled(): return set(json.loads(HANDLED.read_text(encoding='utf-8'))) if HANDLED.exists() else set()
def saved(): return json.loads(SAVED.read_text(encoding='utf-8')) if SAVED.exists() else {}
# The model sometimes writes its one-line description in another language (seen with Qwen4: Dutch, French, German).
# The description is rewritten in the language of the question in a separate step. The query and the label are not touched.
FI = re.compile(r'[\u00e4\u00f6\u00e5]|\b(mitk\u00e4|mik\u00e4|kuinka|montako|miss\u00e4|kuka|ketk\u00e4|asiakkaat|asiakirjat|piirustukset|n\u00e4yt\u00e4|listaa|hae|kaikki|joiden|ovat|onko)\b', re.I)
ENW = set('the of in for with and that which by to from all are is on as or at count list documents document number numbers customers projects have has more than where used searching search find show total'.split())
FOREIGN = set('van het een die der und im wurden les des dans avec leur leurs nel da di il zoek suche op zijn waarin contenant ou du le la el los que con por para alle aan voor naar mit von dem den zu sur pour par dei delle gli sind wird worden'.split())
def _plain(q, s):
    if not s: return s
    fi = bool(FI.search(q)); w = re.findall(r"[a-z\u00e4\u00f6\u00e5']+", s.lower())
    if fi and FI.search(s): return s
    if not fi and w and sum(x in ENW for x in w) / len(w) >= 0.25 and not any(x in FOREIGN for x in w): return s
    try:
        t = L.llm_local('You rewrite one line. Output only the rewritten line and nothing else.', 'Rewrite this description of a database search in plain %s. Keep every name, number and value exactly as written.\n\n%s' % ('Finnish' if fi else 'English', s), max_tokens=120).strip()
        t = (t.splitlines() or [''])[0].lstrip('- ').strip()
        return t or s
    except Exception: return s
def plain_summary(q, s):
    """The description in the language of the question, without wrapping quotes or a 'Query:' prefix."""
    s = re.sub(r'^\s*(query|search|summary|haku)\s*:\s*', '', (_plain(q, s) or '').strip(), flags=re.I)
    for a, b in (('"', '"'), ("'", "'"), ('“', '”')):
        if len(s) > 1 and s.startswith(a) and s.endswith(b) and (s.count(a) == 2 if a == b else s.count(a) == 1 and s.count(b) == 1): s = s[1:-1].strip()
    if s.startswith('"') and s.count('"') % 2: s = s[1:].strip()
    return s
# ---- suggestions while typing, and "closest in the database" after an answer. Both only offer values the asking user can read.
KIND = {('Companies', 'Name'): 'customer', ('Companies', 'City'): 'city', ('Companies', 'Country'): 'country', ('Companies', 'Industry'): 'industry', ('Plants', 'Name'): 'plant', ('Plants', 'City'): 'city',
        ('Users', 'FullName'): 'person', ('Departments', 'Name'): 'department', ('DocumentTypes', 'Name'): 'doctype', ('Disciplines', 'Name'): 'discipline', ('WorkflowPhases', 'Name'): 'phase',
        ('Items', 'Category'): 'itemcat', ('Items', 'Material'): 'material', ('Tags', 'Name'): 'tag'}
ORDER = {'customer': 0, 'person': 0, 'plant': 2, 'city': 1}
NAMEV = {}
for (_t, _c), _vals in LINKER.bycol.items():
    if (_t, _c) in L.NAMECOLS:
        for _v in _vals: NAMEV.setdefault(L.fold(_v), (_v, _t, _c))
NAMEK = sorted(NAMEV)
import difflib
VALS = sorted({(L.fold(v), v, t, c) for (t, c), vals in LINKER.bycol.items() if (t, c) in KIND for v in vals})
_allowed = {}; _al = threading.Lock()
def allowed(uid, t, c):
    k = (uid, t, c)
    with _al:
        if k in _allowed: return _allowed[k]
    _, rows, err = dbx.run(uid, 'SELECT DISTINCT %s FROM s.%s WHERE %s IS NOT NULL' % (c, t, c), maxrows=20000)
    s = {r[0] for r in rows or []} if not err else set()
    with _al: _allowed[k] = s
    return s
def suggest(uid, text):
    if not text or text[-1].isspace(): return []
    words = [(m.group(0), m.start()) for m in re.finditer(r"[\w&\.\-]+", text)]
    for n in (4, 3, 2, 1):
        if len(words) < n: continue
        start = words[-n][1]; p = L.fold(text[start:])
        if len(p) < 3 or L.fold(words[-n][0]) in L.STOP: continue
        hits = [x for x in VALS if x[0] != p and (x[0].startswith(p) or (' ' + p) in x[0])]
        hits.sort(key=lambda x: (not x[0].startswith(p), ORDER.get(KIND[(x[2], x[3])], 3), len(x[0]), x[0]))
        out, seen = [], set()
        for f, v, t, c in hits[:400]:
            if v in seen or v not in allowed(uid, t, c): continue
            seen.add(v); out.append(dict(value=v, kind=KIND[(t, c)], start=start))
            if len(out) >= 7: break
        if out: return out
    return []
def near(uid, q):
    try: links = LINKER.link(q, uid)
    except Exception: return []
    exact = {(a, b) for a, b, t, c, v, how in links if how == 'exact'}; out, seen = [], set()
    for a, b, t, c, v, how in links:
        if how == 'exact' or (a, b) in exact or (t, c) not in KIND or L.fold(q[a:b]) == L.fold(v) or v in seen: continue
        if v not in allowed(uid, t, c): continue
        seen.add(v); out.append(dict(typed=q[a:b], value=v, kind=KIND[(t, c)], start=a, end=b))
    # names typed with a small error that the value index did not link (people above all): compare word pairs with full names
    words = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[\w&]+(?:[\.\-][\w&]+)*", q)]
    covered = [(a, b) for a, b, *_ in links]
    for n in (3, 2):
        for i in range(len(words) - n + 1):
            a, b = words[i][1], words[i + n - 1][2]; f = L.fold(q[a:b])
            if any(L.fold(w[0]) in L.STOP or w[0].isdigit() for w in words[i:i + n]) or f in NAMEV or any(x < b and a < y for x, y in covered): continue
            for k in difflib.get_close_matches(f, NAMEK, n=3, cutoff=0.84):
                v, t, c = NAMEV[k]
                if v in seen or v not in allowed(uid, t, c): continue
                seen.add(v); out.append(dict(typed=q[a:b], value=v, kind=KIND[(t, c)], start=a, end=b)); covered.append((a, b))
    return out[:5]
def enrich(uid, cols, rows):
    """Results that list document numbers get title, type and phase added, read as the asking user."""
    if not rows or not cols: return cols, rows, 0
    low = [str(c or '').lower() for c in cols]
    if 'documentnumber' not in low: return cols, rows, 0
    i = low.index('documentnumber'); nums = sorted({r[i] for r in rows if isinstance(r[i], str) and NUM.match(r[i])})
    if not nums or len(nums) > 250: return cols, rows, 0
    _, info, err = dbx.run(uid, "SELECT d.DocumentNumber, d.Title, dt.Name, w.Name FROM s.Documents d JOIN s.DocumentTypes dt ON dt.DocTypeID = d.DocTypeID LEFT JOIN s.WorkflowPhases w ON w.PhaseID = d.PhaseID WHERE d.DocumentNumber IN (%s)" % ','.join("'%s'" % n for n in nums), 1000)
    if err or not info: return cols, rows, 0
    m = {r[0]: r[1:] for r in info}; add = [(k, j) for j, k in enumerate(('Title', 'Type', 'Phase')) if k.lower() not in low]
    if not add: return cols, rows, 0
    return cols + [k for k, _ in add], [list(r) + [(m.get(r[i]) or (None, None, None))[j] for _, j in add] for r in rows], len(add)
def terms_of(sql):
    out = []
    for arg in re.findall(r"SearchText\(\s*N?'((?:[^']|'')*)'", sql or '', re.I) + re.findall(r"HAE_TEKSTI\(\s*N?'((?:[^']|'')*)'", sql or '', re.I):
        for ph, w in re.findall(r'"([^"]+)"|([\w\u00c0-\u024f]{3,})', arg):
            t = (ph or w).strip('* ')
            if t and t.upper() not in ('AND', 'OR', 'NOT', 'NEAR', 'FORMSOF', 'INFLECTIONAL'): out.append(t)
    return list(dict.fromkeys(out))[:8]
def docinfo(uid, number, aid):
    if not NUM.match(number or ''): return None
    cols, rows, err = dbx.run(uid, "SELECT d.DocumentID, d.DocumentNumber, d.Title, dt.Name, f.Extension, c.Name, p.ProjectCode, p.Name, u.FullName, w.Name, sc.Name, d.CreatedDate, d.ModifiedDate, v.VersionLabel, v.ApprovedDate "
        "FROM s.Documents d JOIN s.DocumentTypes dt ON dt.DocTypeID = d.DocTypeID LEFT JOIN s.FileFormats f ON f.FormatID = d.FormatID LEFT JOIN s.Projects p ON p.ProjectID = d.ProjectID LEFT JOIN s.Companies c ON c.CompanyID = p.CompanyID "
        "LEFT JOIN s.Users u ON u.UserID = d.OwnerID LEFT JOIN s.WorkflowPhases w ON w.PhaseID = d.PhaseID LEFT JOIN s.SecurityClasses sc ON sc.ClassLevel = d.ClassLevel LEFT JOIN s.DocumentVersions v ON v.DocumentID = d.DocumentID AND v.IsLatest = 1 WHERE d.DocumentNumber = '%s'" % number, 5)
    if err or not rows: return None
    r = rows[0]; keys = ('id', 'number', 'title', 'type', 'format', 'customer', 'project', 'project_name', 'owner', 'phase', 'security', 'created', 'modified', 'version', 'approved')
    d = dict(zip(keys, r)); d['snippet'] = None; d['terms'] = []
    a = ANSWERS.get(aid) or {}; terms = terms_of(a.get('sql')) if a.get('uid') == uid else []
    _, tx, e = dbx.run(uid, 'SELECT ContentText FROM s.DocText(%d)' % int(d['id']), 2)
    text = tx[0][0] if tx and tx[0][0] else ''
    d['text'] = (' '.join(text[:1600].split())[:900] + ('…' if len(text) > 900 else '')) if text else None
    if terms and text:
        lowt = text.lower(); pos = [lowt.find(x.lower()) for x in terms]; pos = [p for p in pos if p >= 0]
        if pos: s = max(0, min(pos) - 90); d['snippet'] = ('…' if s else '') + ' '.join(text[s:min(pos) + 170].split()) + '…'; d['terms'] = terms
    del d['id']; return d
def quality():
    since = (dt.datetime.now() - dt.timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
    log = [x for x in jl(LOG) if x.get('t', '') >= since]; fb = {x['aid']: x for x in jl(FB)}
    n = len(log); good = sum(1 for x in log if x.get('state') in ('confident', 'empty')); flagged = sum(1 for x in log if x.get('state') == 'check'); down = sum(1 for x in log if fb.get(x.get('id'), {}).get('ok') is False)
    up = sum(1 for x in log if fb.get(x.get('id'), {}).get('ok') is True)
    WHY = {'check': 'check', 'error': 'error', 'cannot': 'cannot', 'refused': 'refused', 'unchecked': 'unchecked'}
    review = []; hd = handled()
    for x in reversed(log):
        f = fb.get(x.get('id'), {})
        why = 'down' if f.get('ok') is False else WHY.get(x.get('state'))
        if why: review.append(dict(id=x.get('id'), handled=x.get('id') in hd, t=x['t'], q=x['q'], user=UNAME.get(x.get('uid'), str(x.get('uid'))), why=why, state=x.get('state'), note=f.get('note') or x.get('flag') or '', sql=x.get('sql'), ms=x.get('ms')))
    return dict(n=n, good=good, flagged=flagged, down=down, up=up, median_ms=int(statistics.median([x['ms'] for x in log])) if log else None, review=sorted(review, key=lambda r: r['handled'])[:60], open=sum(1 for r in review if not r['handled']))
def review_one(aid):
    x = next((x for x in reversed(jl(LOG)) if x.get('id') == aid), None)
    if not x: return None
    f = next((f for f in reversed(jl(FB)) if f.get('aid') == aid), {})
    return dict(x, user=UNAME.get(x.get('uid'), str(x.get('uid'))), feedback=({True: 'yes', False: 'no'}.get(f.get('ok'))), note=f.get('note') or '', handled=aid in handled())
def status():
    up, model = False, C.MODEL_NAME
    try:
        r = requests.get(L.LOCAL + '/v1/models', timeout=2); up = r.status_code == 200
        if up and not model: model = pathlib.PurePath(str((r.json().get('data') or [{}])[0].get('id') or '')).name
    except Exception: pass
    try: vram = [int(x) for x in subprocess.run(['nvidia-smi', '--query-gpu=memory.used,memory.total', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=5).stdout.strip().splitlines()[0].split(',')]
    except Exception: vram = None
    return dict(model=model or 'not loaded', model_up=up, vram=vram, inflight=L.STATS.get('inflight', 0), cloud=L.load_cloud() is not None, docs=300000)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype='application/json', extra=None):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype + '; charset=utf-8'); self.send_header('Content-Length', str(len(b)))
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def uid(self, v):
        v = int(v)
        if v not in UNAME: raise ValueError('unknown user')
        return v
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == '/': return self.send(200, (V / UI_FILE).read_bytes(), 'text/html')
            if u.path == '/favicon.ico': return self.send(204, b'', 'image/x-icon')
            if FONT.fullmatch(u.path):
                f = V / 'fonts' / u.path[7:]
                return self.send(200, f.read_bytes(), 'font/woff2', {'Cache-Control': 'max-age=604800'}) if f.is_file() else self.send(404, dict(error='not found'))
            if u.path == '/api/users': return self.send(200, dict(users=USERS, cloud_available=L.load_cloud() is not None))
            if u.path == '/api/status': return self.send(200, status())
            if u.path == '/api/busy': return self.send(200, dict(inflight=L.STATS.get('inflight', 0)))
            if u.path == '/api/quality': return self.send(200, quality())
            if u.path == '/api/review':
                d = review_one(q.get('id'))
                return self.send(200, d) if d else self.send(404, dict(error='not found'))
            if u.path == '/api/suggest': return self.send(200, dict(items=suggest(self.uid(q.get('uid')), q.get('q', '')[:300])))
            if u.path == '/api/doc':
                d = docinfo(self.uid(q.get('uid')), q.get('number'), q.get('aid'))
                return self.send(200, d) if d else self.send(404, dict(error='not found or not visible to this user'))
            if u.path == '/api/history':
                uid = self.uid(q.get('uid')); seen, out = set(), []
                for x in reversed(jl(LOG)):
                    if x.get('uid') == uid and x['q'] not in seen: seen.add(x['q']); out.append(x['q'])
                    if len(out) >= 8: break
                return self.send(200, dict(recent=out, saved=saved().get(str(uid), [])))
            if u.path == '/api/log.csv':
                import csv, io
                fb = {x['aid']: x for x in jl(FB)}; s = io.StringIO(); w = csv.writer(s); w.writerow(['time', 'user', 'question', 'label', 'seconds', 'rows', 'feedback', 'note', 'query'])
                for x in jl(LOG): f = fb.get(x.get('id'), {}); w.writerow([x.get('t'), UNAME.get(x.get('uid'), x.get('uid')), x.get('q'), x.get('state'), round((x.get('ms') or 0) / 1000, 1), x.get('rows'), {True: 'yes', False: 'no'}.get(f.get('ok'), ''), f.get('note', ''), ' '.join((x.get('sql') or '').split())])
                return self.send(200, ('\ufeff' + s.getvalue()).encode('utf-8'), 'text/csv', {'Content-Disposition': 'attachment; filename="question-log.csv"'})
            self.send(404, dict(error='not found'))
        except Exception as e: self.send(400, dict(error=repr(e)[:200]))
    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))).decode('utf-8'))
            if self.path == '/api/feedback':
                if d.get('aid') not in ANSWERS: return self.send(400, dict(error='unknown answer'))
                append(FB, dict(t=time.strftime('%Y-%m-%d %H:%M:%S'), aid=d['aid'], ok=bool(d.get('ok')), note=str(d.get('note') or '')[:300])); return self.send(200, dict(ok=True))
            if self.path == '/api/handled':
                with _wl:
                    h = handled(); (h.add if d.get('handled') else h.discard)(str(d.get('id'))[:40]); HANDLED.write_text(json.dumps(sorted(h)), encoding='utf-8')
                return self.send(200, dict(ok=True))
            if self.path in ('/api/saved', '/api/saved/delete'):
                uid = str(self.uid(d.get('uid'))); q = str(d.get('question', '')).strip()[:600]
                with _wl:
                    s = saved(); lst = [x for x in s.get(uid, []) if x != q]
                    if self.path == '/api/saved' and q: lst = [q] + lst
                    s[uid] = lst[:12]; SAVED.write_text(json.dumps(s, ensure_ascii=False), encoding='utf-8')
                return self.send(200, dict(saved=s[uid]))
            if self.path != '/api/ask': return self.send(404, dict(error='not found'))
            q = str(d.get('question', '')).strip()[:600]; uid = self.uid(d.get('uid'))
            if not q: return self.send(400, dict(error='bad request'))
            cfg = L.Cfg(cloud=bool(d.get('cloud')), style='leg' if d.get('style') == 'leg' else 's')
            r = ladder2.answer(q, uid, cfg, LINKER)
            if r.get('summary'): r['summary'] = plain_summary(q, r['summary'])
            total = len(r['rows']) if r.get('rows') is not None else None
            cols, rows, added = enrich(uid, r.get('columns'), (r['rows'] or [])[:200]) if r.get('rows') is not None else (r.get('columns'), None, 0)
            aid = uuid.uuid4().hex[:12]; ANSWERS[aid] = dict(uid=uid, sql=r.get('sql'))
            if len(ANSWERS) > 2000: ANSWERS.pop(next(iter(ANSWERS)))
            flag = next((s['what'] for s in reversed(r.get('steps') or []) if str(s.get('what', '')).startswith('flagged')), '')
            out = dict(r, id=aid, columns=cols, rows=rows, total_rows=total, added_columns=added, near=near(uid, q) if r['state'] not in ('refused', 'cannot') else [])
            if not d.get('warm'): append(LOG, dict(t=time.strftime('%Y-%m-%d %H:%M:%S'), id=aid, uid=uid, q=q, state=r['state'], ms=r['ms'], rows=total, cloud=r['cloud_used'], flag=flag, sql=r.get('sql'), alt_sql=r.get('alt_sql'), summary=r.get('summary'), hints=r.get('hints'), steps=[str(s.get('what')) for s in r.get('steps') or []], near=[n['value'] for n in out['near']]))
            self.send(200, out)
        except Exception as e:
            self.send(500, dict(error=repr(e)[:300]))
if __name__ == '__main__':
    host, port = opt('--host', '127.0.0.1'), int(opt('--port', '8095'))
    print('search screen on http://%s:%d  (%d linked values)' % (host, port, LINKER.nvals), flush=True)
    ThreadingHTTPServer((host, port), H).serve_forever()
