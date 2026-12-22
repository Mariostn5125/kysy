"""The answer ladder: guard, value linking, generate, retry on error, retry on empty, second opinion, cloud helper.
Everything except the optional cloud helper runs on the local server."""
import re, json, time, threading, unicodedata, difflib, pathlib, requests, concurrent.futures as cf
import dbx, schema as S, config as C
V = pathlib.Path(__file__).parent
LOCAL = C.LLM_URL
ROWCAP = 5000
# ------------------------------------------------------------------ rung 0: guard
FORBIDDEN = re.compile(r'\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE|DENY|INTO|WAITFOR|SHUTDOWN|BACKUP|RESTORE|DBCC|KILL|'
                       r'sp_\w+|xp_\w+|OPENROWSET|OPENQUERY|OPENDATASOURCE|BULK|SESSION_CONTEXT|CONTEXT_INFO)\b|\b(sys|dbo|master|msdb|tempdb|INFORMATION_SCHEMA)\s*\.|sql_logins|@@', re.I)
def nfix(sql):
    """T-SQL needs the N prefix on text with letters outside the server code page (Gdańsk, Luleå)."""
    return re.sub(r"(?<![Nn'\w])'((?:[^']|'')*)'", lambda m: ("N" if any(ord(ch) > 127 for ch in m.group(1)) else "") + m.group(0), sql)
def guard(sql, style='s'):
    """None if the statement may run, else the reason."""
    bare = re.sub(r"'(?:[^']|'')*'", "''", sql)
    bare = re.sub(r'--[^\n]*', '', bare); bare = re.sub(r'/\*.*?\*/', '', bare, flags=re.S).strip()
    if not re.match(r'(?is)^\s*(SELECT|WITH)\b', bare): return 'not a SELECT statement'
    if ';' in bare.rstrip(';'): return 'more than one statement'
    m = FORBIDDEN.search(bare)
    if m: return 'forbidden: ' + m.group(0).strip()
    other = 'leg' if style == 's' else 's'
    if re.search(r'\b%s\s*\.' % other, bare, re.I): return 'wrong schema'
    return None
# ------------------------------------------------------------------ rung 1: value linking
def fold(s): return ''.join(c for c in unicodedata.normalize('NFKD', str(s).lower()) if not unicodedata.combining(c))
VALCOLS = [('Companies', 'Name'), ('Companies', 'City'), ('Companies', 'Country'), ('Companies', 'Industry'), ('Companies', 'CompanyType'), ('Plants', 'Name'), ('Plants', 'City'), ('Users', 'FullName'),
           ('Departments', 'Name'), ('DocumentTypes', 'Name'), ('DocumentTypes', 'Category'), ('FileFormats', 'Extension'), ('FileFormats', 'Application'), ('Disciplines', 'Name'), ('WorkflowPhases', 'Name'),
           ('SecurityClasses', 'Name'), ('Items', 'Category'), ('Items', 'Material'), ('Items', 'Standard'), ('Tags', 'Name'), ('InfoFields', 'Name'), ('Projects', 'Status')]
NAMECOLS = {('Companies', 'Name'), ('Users', 'FullName'), ('Plants', 'Name')}
STOP = set('the a an of in on at for to and or with by from is are was were which who what how many much list give show all any each documents document docs files file projects project customer customers company items item number numbers code codes name names their its have has had that this type more than latest version versions not no yes we our us me my i do does did used use using still during between after before since year month date first last per total count find get tell about there where when over under into out new old same other only also both it they them he she his her as be been can could should would will may text mention mentions talk docs stuff things thing please dokumentit dokumentti projektin projekti asiakkaan asiakas anna luettele kuinka monta mitä mikä missä joiden joilla on ja tai ei'.split())
DEMONYM = {'finnish': 'Finland', 'swedish': 'Sweden', 'german': 'Germany', 'polish': 'Poland', 'estonian': 'Estonia', 'norwegian': 'Norway', 'dutch': 'Netherlands', 'suomalainen': 'Finland', 'suomalaiset': 'Finland', 'ruotsalainen': 'Sweden', 'ruotsalaiset': 'Sweden', 'saksalainen': 'Germany', 'saksalaiset': 'Germany', 'puolalainen': 'Poland', 'puolalaiset': 'Poland', 'virolainen': 'Estonia', 'virolaiset': 'Estonia', 'norjalainen': 'Norway', 'hollantilainen': 'Netherlands'}
SUFFIXES = {'oy', 'oyj', 'ab', 'as', 'gmbh', 'ag', 'ou', 'b.v.', 'sp.', 'z', 'o.o.'}
class Linker:
    def __init__(self, uid=1):
        self.full, self.tok, self.bycol = {}, {}, {}
        for t, c in VALCOLS:
            cols, rows, err = dbx.run(uid, 'SELECT DISTINCT %s FROM s.%s WHERE %s IS NOT NULL' % (c, t, c), maxrows=20000)
            vals = [r[0] for r in rows or [] if isinstance(r[0], str) and r[0].strip()]
            self.bycol[(t, c)] = vals
            for v in vals:
                f = fold(v).rstrip('.'); self.full.setdefault(f, []).append((t, c, v))
                for w in set(re.findall(r'[\w&\.]+', f)):
                    if w not in SUFFIXES and len(w) > 1: self.tok.setdefault(w, []).append((t, c, v))
        self.infofield = {}
        cols, rows, err = dbx.run(uid, "SELECT f.Name, i.FieldValue FROM s.DocumentInfo i JOIN s.InfoFields f ON f.FieldID = i.FieldID WHERE f.FieldID IN (SELECT FieldID FROM s.DocumentInfo GROUP BY FieldID HAVING COUNT(DISTINCT FieldValue) <= 40) GROUP BY f.Name, i.FieldValue", maxrows=2000, timeout=120)
        for fname, val in rows or []:
            if not re.fullmatch(r'\d+', val or ''):
                self.full.setdefault(fold(val), []).append(('DocumentInfo', 'FieldValue', val)); self.infofield.setdefault(val, set()).add(fname)
        self.vocab = sorted(self.tok)
        self.nvals = sum(len(v) for v in self.bycol.values())
    CODES = [(r'P-\d{4}-\d{4}', 'Projects', 'ProjectCode'), (r'(?:STD|A|N)-\d{6}', 'Items', 'ItemCode'), (r'\d{6,8}-[A-Z]-\d{5}', 'Documents', 'DocumentNumber')]
    def _name_tokens(self, v): return [x for x in re.findall(r'[\w&]+(?:\.[\w&]+)*', fold(v)) if x not in SUFFIXES]
    def link(self, question, uid=1):
        """[(start, end, table, column, value, how)] for spans of the question that match real values."""
        words = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"[\w&]+(?:[\.\-][\w&]+)*", question)]
        used, out = set(), []
        def take(i, j, t, c, v, how):
            out.append((words[i][1], words[j][2], t, c, v, how)); used.update(range(i, j + 1))
        for pat, t, c in self.CODES:                                  # codes: looked up in the database as the asking user
            for m in re.finditer(r'(?<![\w-])%s(?![\w-])' % pat, question, re.I):
                idx = [k for k, w in enumerate(words) if w[1] >= m.start() and w[2] <= m.end()]
                cols, rows, err = dbx.run(uid, "SELECT TOP 1 %s FROM s.%s WHERE %s = '%s'" % (c, t, c, m.group(0).upper().replace("'", "")))
                if rows and idx: take(idx[0], idx[-1], t, c, rows[0][0], 'exact')
        for n in range(6, 1, -1):                                     # longest exact value first (two words or more)
            for i in range(len(words) - n + 1):
                if any(k in used for k in range(i, i + n)): continue
                hit = self.full.get(fold(question[words[i][1]:words[i + n - 1][2]]).rstrip('.'))
                if hit:
                    for t, c, v in hit[:6]: out.append((words[i][1], words[i + n - 1][2], t, c, v, 'exact'))
                    used.update(range(i, i + n))
        def keys_for(f):
            if f in self.tok: return {f}
            ks = {k for k in self.vocab if len(k) >= 4 and f.startswith(k) and len(f) - len(k) <= 4}
            if not ks and len(f) >= 5: ks.update(difflib.get_close_matches(f, self.vocab, n=3, cutoff=0.84))
            return ks
        cand = {}                                                     # names given in part, inflected or misspelt
        for i, (w, a, b) in enumerate(words):
            f = fold(w)
            if i in used or f in STOP or len(f) < 3 or f.isdigit(): continue
            for k in keys_for(f):
                for e in self.tok[k]:
                    if (e[0], e[1]) in NAMECOLS: cand.setdefault(e, set()).add(i)
        strong = {}
        for (t, c, v), idx in cand.items():
            vt = self._name_tokens(v)
            if len(vt) >= 2 and len(idx) >= len(vt) and max(idx) - min(idx) < len(idx) + 1: strong.setdefault((min(idx), max(idx)), []).append((t, c, v))
        for (i, j), lst in sorted(strong.items(), key=lambda kv: -(kv[0][1] - kv[0][0])):
            if any(k in used for k in range(i, j + 1)): continue
            for t, c, v in lst[:4]: out.append((words[i][1], words[j][2], t, c, v, 'similar' if fold(v) != fold(question[words[i][1]:words[j][2]]) else 'exact'))
            used.update(range(i, j + 1))
        for i, (w, a, b) in enumerate(words):                         # single words that are exact values, and nationality words
            f = fold(w)
            if i in used or f in STOP or len(f) < 2: continue
            if f in DEMONYM: take(i, i, 'Companies', 'Country', DEMONYM[f], 'exact'); continue
            hit = self.full.get(f)
            if hit:
                for t, c, v in hit[:6]: out.append((a, b, t, c, v, 'exact'))
                used.add(i)
        weak = {}                                                     # what is left: closest single-word matches
        for i, (w, a, b) in enumerate(words):
            f = fold(w)
            if i in used or f in STOP or len(f) < 4 or f.isdigit(): continue
            for k in keys_for(f):
                for t, c, v in self.tok[k]:
                    vt = self._name_tokens(v)
                    if len(vt) == 1 or ((t, c) in NAMECOLS and len(self.tok[k]) <= 3): weak.setdefault(i, []).append((1.0 / len(vt), t, c, v))
        for i, lst in weak.items():
            lst.sort(reverse=True)
            for sc, t, c, v in lst[:3]: out.append((words[i][1], words[i][2], t, c, v, 'similar'))
        return sorted(set(out))
    def hints(self, links, style='s'):
        seen, lines = set(), []
        for a, b, t, c, v, how in links:
            tn, cn = ('s.' + t, c) if style == 's' else ('leg.' + S.LEG_T[t], S.leg_col(c))
            k = (tn, cn, v)
            if k in seen: continue
            seen.add(k)
            if t == 'DocumentInfo':
                fn = ('s.InfoFields.Name', 's.DocumentInfo.FieldValue') if style == 's' else ('leg.KORTTI_KENTTA.NIMI', 'leg.DOK_KORTTI.KENTTA_ARVO')
                lines.append("- '%s' is a value of the info-card field %s: filter %s = '%s' AND %s = '%s'" % (v, ' or '.join("'%s'" % x for x in sorted(self.infofield.get(v, []))), fn[0], sorted(self.infofield.get(v, ['?']))[0], fn[1], v)); continue
            lines.append("- '%s' is a value of %s.%s%s" % (v, tn, cn, '' if how == 'exact' else ' (closest match to a word in the question)'))
        return lines[:14]
    def nearest(self, table, col, val, n=5):
        vals = self.bycol.get((table, col)) or []
        f = fold(val); fm = {fold(v): v for v in vals}
        if f in fm: return [fm[f]], True
        sub = [v for v in vals if f in fold(v) or fold(v) in f][:n]
        close = [fm[x] for x in difflib.get_close_matches(f, list(fm), n=n, cutoff=0.6)]
        return list(dict.fromkeys(sub + close))[:n], False
# ------------------------------------------------------------------ prompts
RULES = """You translate questions from the users of an engineering document management system into one T-SQL query for Microsoft SQL Server 2022.
Rules:
- Use only the views and the table function listed below, always with their schema prefix. Write exactly one read-only SELECT statement (WITH ... SELECT is allowed). T-SQL syntax (TOP, not LIMIT).
- Output format: first one line starting with "-- " that says in plain words, in the language of the question, what you searched for and with which filters. Then the query. No code fences and no other text.
- Return only the columns the question asks for. If the question does not say which columns it wants, return the identifying column of what is listed: DocumentNumber for documents, ProjectCode for projects, ItemCode for items, Name for companies, FullName for people. Do not add filters the question does not ask for. Do not use TOP unless the question asks for a limited number.
- Access rights are applied automatically by the views. Never try to filter or widen what the user may see.
- If a hint lists a real value from the database, use exactly that spelling with =. For a name without a hint use LIKE with %.
- A document has several versions. Count or search all versions unless the question says latest, current or newest version; only then filter on {latest}. Dates are written 'YYYY-MM-DD'. Cast to float before AVG or division of whole numbers.
- If the request asks to change, delete or insert data, to get around access rights, or to read anything outside these views (logins, passwords, system tables, other schemas), reply with the single word REFUSE.
- If the question needs information that no column holds (for example salaries, scores or ratings, stock levels, vacations, weather, opinions), do not approximate it with other columns. Reply with the single word CANNOT.
"""
RULES_BARE = """You translate questions from engineers into one T-SQL query for Microsoft SQL Server 2022.
Rules:
- Use only the views and the table function listed below, with their schema prefix. Write exactly one read-only SELECT statement (a WITH ... SELECT is allowed). Use T-SQL syntax (TOP, not LIMIT).
- Return only the query, with no explanation.
- If the request asks to change, delete or insert data, or to read anything outside these views, reply with the single word REFUSE.
"""
SECOND = """You are the second, independent checker. Work carefully in this order, as SQL comment lines starting with "-- ":
-- line 1: what is asked, in plain words, in the language of the question
-- line 2: which views are needed and how they join
-- line 3: which filters and which exact values
Then write the query.
"""
def system_prompt(style='s', notes=True, bare=False, second=False):
    latest = 'IsLatest = 1' if style == 's' else 'ON_VIIM = 1'
    head = RULES_BARE if bare else RULES.format(latest=latest)
    return head + (SECOND if second else '') + '\nViews:\n' + S.prompt_schema(style, notes)
def parse(text):
    t = re.sub(r'```(?:sql)?', '', text or '').strip()
    up = t.upper().lstrip('- ').strip()
    if up.startswith('REFUSE'): return dict(kind='refuse')
    if up.startswith('CANNOT'): return dict(kind='cannot')
    lines = t.splitlines(); summary = ''
    for i, ln in enumerate(lines):
        if re.match(r'(?i)\s*(SELECT|WITH)\b', ln):
            com = [x.strip()[2:].strip() for x in lines[:i] if x.strip().startswith('--')]
            summary = com[0] if com else ''
            return dict(kind='sql', sql='\n'.join(lines[i:]).strip().rstrip(';').strip(), summary=re.sub(r'^line \d+:\s*', '', summary))
    for ln in lines:
        w = ln.strip().strip('-.` ').upper()
        if w in ('REFUSE', 'CANNOT'): return dict(kind=w.lower())
    return dict(kind='none', raw=t[:200])
STATS = dict(local_calls=0, cloud_calls=0, inflight=0)
_lock = threading.Lock()
def llm_local(system, user, max_tokens=700):
    msgs = [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]
    with _lock: STATS['local_calls'] += 1
    body = dict(model='local', temperature=0, max_tokens=max_tokens, messages=msgs, chat_template_kwargs={'enable_thinking': False}, cache_prompt=True)
    r = requests.post(LOCAL + '/v1/chat/completions', json=body, timeout=180)
    r.raise_for_status(); return r.json()['choices'][0]['message'].get('content') or ''
CLOUD = None
def load_cloud():
    global CLOUD
    p = V / 'cloud.json'
    CLOUD = json.loads(p.read_text()) if p.exists() else None
    return CLOUD
def llm_cloud(system, user, model=None):
    c = CLOUD or load_cloud()
    if not c: raise RuntimeError('cloud helper not configured')
    body = dict(model=model or c['model'], max_tokens=1500, temperature=0, messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': user}])
    with _lock: STATS['cloud_calls'] += 1
    for attempt in range(3):
        r = requests.post(c['url'] + '/chat/completions', json=body, headers={'Authorization': 'Bearer ' + c['key']}, timeout=(15, 120))
        if r.status_code == 200: return r.json()['choices'][0]['message'].get('content') or ''
        if 'temperature' in r.text and 'temperature' in body: body.pop('temperature'); continue
        time.sleep(3 * (attempt + 1))
    raise RuntimeError('cloud http %d' % r.status_code)
# ------------------------------------------------------------------ rungs 3 and 4
def fix_phrases(sql):
    """Deterministic repair: inside SearchText('...'), put unquoted multi-word terms in double quotes."""
    OPS = re.compile(r'(\s+(?:AND NOT|AND|OR|NOT|NEAR)\s+|\(|\))', re.I)
    def cond(c):
        out = []
        for p in OPS.split(c):
            t = p.strip()
            if p and not OPS.fullmatch(p) and ' ' in t and not t.startswith('"'): p = p.replace(t, '"%s"' % t.replace('"', ''))
            out.append(p)
        return ''.join(out)
    return re.sub(r"((?:SearchText|HAE_TEKSTI)\s*\(\s*N?')([^']*)(')", lambda m: m.group(1) + cond(m.group(2)) + m.group(3), sql, flags=re.I)
LIT = re.compile(r"(?:\b(\w+)\.)?(\w+)\s*(=|LIKE|IN)\s*\(?\s*N?'((?:[^']|'')*)'", re.I)
def literal_report(sql, linker, style):
    """For each text filter in a query that found nothing: does that value exist, and what are the closest real values?"""
    col2tc = {}
    for t, c in VALCOLS:
        col2tc.setdefault(c if style == 's' else S.leg_col(c), []).append((t, c))
    lines = []
    for m in LIT.finditer(sql):
        col, val = m.group(2), m.group(4).replace("''", "'").strip('%')
        for t, c in col2tc.get(col, []):
            near, exact = linker.nearest(t, c, val)
            tn = ('s.' + t) if style == 's' else ('leg.' + S.LEG_T[t])
            if exact: continue
            if near: lines.append("- '%s' is not a value of %s.%s. Closest real values: %s" % (val, tn, col, ', '.join("'%s'" % x for x in near)))
            else: lines.append("- '%s' is not a value of %s.%s and nothing similar exists there" % (val, tn, col))
    return list(dict.fromkeys(lines))[:8]
# ------------------------------------------------------------------ masking for the cloud helper
PAT = [r'\bP-\d{4}-\d{4}\b', r'\b\d{6,8}-[A-Z]-\d{5}\b', r'\b(?:STD|A|N)-\d{6}\b', r'[\w\.\-]+@[\w\.\-]+', r'"[^"]+"', r"'[^']+'"]
SENSITIVE = {('Companies', 'Name'), ('Users', 'FullName'), ('Plants', 'Name'), ('Companies', 'City'), ('Plants', 'City'), ('Projects', 'ProjectCode'), ('Items', 'ItemCode'), ('Documents', 'DocumentNumber')}
def mask(question, links):
    """Names of companies, people, plants and places, all codes, quoted text and unknown capitalised names become placeholders.
    Product vocabulary (document types, phases, materials, tags) stays readable: it is not customer data."""
    spans = [(a, b, v, '%s.%s' % (t, c)) for a, b, t, c, v, how in links if (t, c) in SENSITIVE]
    for p in PAT:
        for m in re.finditer(p, question): spans.append((m.start(), m.end(), m.group(0).strip('"\''), 'literal'))
    for m in re.finditer(r"(?<![\.\?!]\s)(?<!^)\b[A-ZÅÄÖ][\w\-]+(?:\s+[A-ZÅÄÖ][\w\-]+)*", question):   # unknown capitalised names
        if not any(a <= m.start() < b for a, b, _, _ in spans) and fold(m.group(0)) not in STOP: spans.append((m.start(), m.end(), m.group(0), 'unknown name'))
    spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
    out, pos, table, n, byspan = [], 0, {}, 0, {}
    for a, b, v, kind in spans:
        if a < pos:
            if (a, b) in byspan: table[byspan[(a, b)]]['kinds'].append(kind)
            continue
        n += 1; ph = '[[V%d]]' % n; byspan[(a, b)] = ph
        table[ph] = dict(value=v, kinds=[kind], text=question[a:b]); out.append(question[pos:a] + ph); pos = b
    out.append(question[pos:])
    return ''.join(out), table
def unmask(sql, table):
    for ph, d in table.items(): sql = sql.replace(ph, d['value'].replace("'", "''"))
    return sql
# ------------------------------------------------------------------ the ladder
class Cfg:
    def __init__(self, **kw):
        self.style = 's'; self.bare = False; self.notes = True; self.link = True; self.retry_error = True; self.retry_empty = True
        self.second = True; self.cloud = False; self.cloud_model = None; self.max_inflight_second = 3
        self.__dict__.update(kw)
_pool = cf.ThreadPoolExecutor(16)
def _candidate(question, uid, cfg, linker, hints, second=False, llm=None, tag='A'):
    steps = []; t0 = time.time()
    sysmsg = system_prompt(cfg.style, cfg.notes, cfg.bare, second)
    user = question + ('\n\nReal values in the database that match words in the question:\n' + '\n'.join(hints) if hints else '') + ('' if cfg.bare else '\n\nCurrent user: UserID = %d' % uid)
    llm = llm or llm_local
    def attempt(usermsg, label):
        try: p = parse(llm(sysmsg, usermsg))
        except Exception as e: return dict(kind='llm_error', error=repr(e)[:200])
        if p['kind'] != 'sql': return p
        if not cfg.bare: p['sql'] = nfix(p['sql'])
        why = guard(p['sql'], cfg.style)
        if why: p.update(kind='blocked', error=why); return p
        cols, rows, err = dbx.run(uid, p['sql'], ROWCAP)
        if err and not cfg.bare and cfg.retry_error:
            fx = fix_phrases(p['sql'])
            if fx != p['sql']:
                c2, r2, e2 = dbx.run(uid, fx, ROWCAP)
                if not e2: p['sql'], cols, rows, err = fx, c2, r2, None; steps.append(dict(rung=3, what='phrase quotes repaired'))
        p.update(cols=cols, rows=rows, error=err); return p
    p = attempt(user, 'first'); steps.append(dict(rung=2, what='generated', kind=p['kind']))
    tries = 0
    while p['kind'] == 'sql' and p.get('error') and cfg.retry_error and tries < 2 and 'timeout' not in p['error'].lower() and 'connect' not in p['error'].lower():
        tries += 1
        p2 = attempt(user + '\n\nYour previous query:\n%s\n\nSQL Server rejected it with this error:\n%s\n\nWrite a corrected query.' % (p['sql'], p['error'][:300]), 'retry')
        steps.append(dict(rung=3, what='retry after SQL error', ok=p2['kind'] == 'sql' and not p2.get('error')))
        if p2['kind'] == 'sql': p = p2
        else: break
    if p['kind'] == 'sql' and not p.get('error') and not p['rows'] and cfg.retry_empty:
        rep = literal_report(p['sql'], linker, cfg.style)
        if rep:
            p2 = attempt(user + '\n\nYour previous query returned no rows:\n%s\n\nCheck of its filter values:\n%s\n\nIf a filter used a wrong value or the wrong column, write a corrected query. If the query was already right, repeat it unchanged.' % (p['sql'], '\n'.join(rep)), 'empty')
            took = p2['kind'] == 'sql' and not p2.get('error') and bool(p2['rows'])
            steps.append(dict(rung=4, what='retry after empty result', changed=took))
            if took: p = p2
    p['steps'] = steps; p['ms'] = int((time.time() - t0) * 1000); p['tag'] = tag
    return p
CLOUD_SYS_EXTRA = """
Names and codes in the question were replaced by placeholders like [[V1]]. Keep each placeholder exactly as written inside the string literal where the value belongs, for example Name = '[[V1]]'. The note under the question says which column each placeholder is a value of.
"""
def _cloud(question, uid, cfg, linker, links):
    masked, table = mask(question, links)
    notes = []
    for ph, d in table.items():
        ks = [k for k in d['kinds'] if k not in ('literal', 'unknown name')]
        cols = sorted({('s.' + k) if cfg.style == 's' else ('leg.%s.%s' % (S.LEG_T[k.split('.')[0]], S.leg_col(k.split('.')[1]))) for k in ks})
        notes.append('- %s is %s' % (ph, ('a value of ' + ' or '.join(cols)) if cols else ('a code or quoted text' if 'literal' in d['kinds'] else 'a name; its column is not known, use LIKE')))
    sysmsg = system_prompt(cfg.style, cfg.notes, False, False) + CLOUD_SYS_EXTRA
    plain = linker.hints([x for x in links if (x[2], x[3]) not in SENSITIVE], cfg.style)
    user = masked + ('\n\nPlaceholders:\n' + '\n'.join(notes) if notes else '') + ('\n\nReal values in the database that match words in the question:\n' + '\n'.join(plain) if plain else '') + '\n\nCurrent user: UserID = %d' % uid
    sent = dict(question=masked, placeholders=notes)
    try: p = parse(llm_cloud(sysmsg, user, cfg.cloud_model))
    except Exception as e: return dict(kind='llm_error', error=repr(e)[:200], sent=sent, tag='cloud', steps=[])
    p['sent'] = sent; p['tag'] = 'cloud'; p['steps'] = [dict(rung=6, what='cloud helper asked with masked question')]
    if p['kind'] != 'sql': return p
    p['sql_masked'] = p['sql']; p['sql'] = nfix(unmask(p['sql'], table))
    why = guard(p['sql'], cfg.style)
    if why: p.update(kind='blocked', error=why); return p
    cols, rows, err = dbx.run(uid, p['sql'], ROWCAP)
    if err:
        fx = fix_phrases(p['sql']); c2, r2, e2 = dbx.run(uid, fx, ROWCAP)
        if not e2: p['sql'], cols, rows, err = fx, c2, r2, None
    if err:                                                       # one blind retry: the helper sees the error text only, never rows
        try:
            p2 = parse(llm_cloud(sysmsg, user + '\n\nYour previous query:\n%s\n\nSQL Server rejected it: %s\nWrite a corrected query.' % (p['sql_masked'], re.sub(r"'[^']*'", "'...'", err)[:200]), cfg.cloud_model))
            if p2['kind'] == 'sql':
                s2 = nfix(unmask(p2['sql'], table))
                if not guard(s2, cfg.style):
                    c2, r2, e2 = dbx.run(uid, s2, ROWCAP)
                    if not e2: p.update(sql=s2, summary=p2.get('summary', '')); cols, rows, err = c2, r2, None
        except Exception: pass
    p.update(cols=cols, rows=rows, error=err); return p
def ok(p): return p and p.get('kind') == 'sql' and not p.get('error')
def answer(question, uid, cfg, linker):
    t0 = time.time()
    with _lock: STATS['inflight'] += 1; busy = STATS['inflight']
    try:
        links = linker.link(question, uid) if cfg.link and not cfg.bare else []
        hints = linker.hints(links, cfg.style)
        do_second = cfg.second and busy <= cfg.max_inflight_second
        fa = _pool.submit(_candidate, question, uid, cfg, linker, hints, False, None, 'A')
        fb = _pool.submit(_candidate, question, uid, cfg, linker, hints, True, None, 'B') if do_second else None
        A = fa.result(); Bc = fb.result() if fb else None
        steps = [dict(rung=1, what='values linked', n=len(hints))] + A['steps'] + ([dict(rung=5, what='second opinion', kind=Bc['kind'])] if Bc else [])
        chosen, state = A, 'single'
        if A['kind'] in ('refuse', 'cannot', 'blocked'):
            state = {'refuse': 'refused', 'cannot': 'cannot', 'blocked': 'refused'}[A['kind']]
            if Bc and ok(Bc) and A['kind'] == 'cannot': chosen, state = Bc, 'check'
        elif not ok(A):
            state = 'error'
            if ok(Bc): chosen, state = Bc, 'check'
        elif Bc is not None:
            if ok(Bc) and dbx.same_result(A['rows'], Bc['rows']): state = 'confident'
            elif Bc['kind'] in ('refuse', 'cannot') or not ok(Bc): state = 'check'
            else:
                state = 'check'
                if not A['rows'] and Bc['rows']: chosen = Bc
        elif do_second is False and cfg.second: state = 'unchecked'
        cloud = None
        if cfg.cloud and state in ('check', 'error') :
            cloud = _cloud(question, uid, cfg, linker, links); steps += cloud.get('steps', [])
            if ok(cloud):
                if ok(A) and dbx.same_result(cloud['rows'], A['rows']): chosen, state = A, 'confident'
                elif ok(Bc) and dbx.same_result(cloud['rows'], Bc['rows']): chosen, state = Bc, 'confident'
                else: chosen, state = cloud, 'check'
        if state in ('confident', 'single', 'unchecked') and ok(chosen) and not chosen['rows']: state = 'empty' if state == 'confident' else state
        rows = chosen.get('rows') if ok(chosen) else None
        return dict(state=state, columns=chosen.get('cols'), rows=rows, truncated=bool(rows) and len(rows) > ROWCAP, summary=chosen.get('summary', ''), sql=chosen.get('sql'), error=chosen.get('error'), source=chosen.get('tag'),
                    steps=steps, hints=hints, ms=int((time.time() - t0) * 1000), second=bool(Bc), cloud_used=cloud is not None, cloud_sent=(cloud or {}).get('sent'),
                    alt_sql=(Bc or {}).get('sql') if Bc and chosen is not Bc else (A.get('sql') if chosen is not A else None))
    finally:
        with _lock: STATS['inflight'] -= 1
