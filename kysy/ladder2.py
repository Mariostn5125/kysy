"""Ladder v2: changes made AFTER the test freeze, driven by the fresh hand-written questions (set A).
ladder.py holds the logic that was frozen before the held-back test; this module wraps it. What is new:
  1. value linking: plural forms ("welding procedures" -> 'Welding procedure'), three more value columns, e-mail addresses
  2. coverage check: every value recognised in the question must be used by the query; if not, one retry, then the answer is flagged
  3. shape check: "how many ..." must return one row; if not, one retry
  4. masking v2 for the cloud helper (maskfix.py)"""
import re, time, threading
import dbx, ladder as L, maskfix
L.mask = maskfix.mask2
EXTRA = [('Deliveries', 'Method'), ('ProjectMembers', 'Role'), ('DocumentLinks', 'LinkType')]
for e in EXTRA:
    if e not in L.VALCOLS: L.VALCOLS.append(e)
def plurals(f):
    if not f or not f[-1].isalpha() or f.endswith('s'): return []
    out = [f + 's']
    if f.endswith('y') and len(f) > 2 and f[-2] not in 'aeiou': out.append(f[:-1] + 'ies')
    if f.endswith(('x', 'ch', 'sh')): out.append(f + 'es')
    return out
EMAIL = re.compile(r'[\w\.\-]+@[\w\.\-]+\.\w+')
class Linker2(L.Linker):
    def __init__(self, uid=1):
        super().__init__(uid)
        add = {}
        for f, ents in self.full.items():
            keep = [e for e in ents if (e[0], e[1]) not in L.NAMECOLS and e[1] not in ('City', 'Country', 'FieldValue', 'Extension', 'Material', 'Standard')]
            for pl in plurals(f) if keep else []:
                if pl not in self.full: add.setdefault(pl, []).extend(keep)
        self.full.update(add); self._cache = {}; self._clock = threading.Lock()
    def link(self, question, uid=1):
        k = (question, uid)
        with self._clock:
            if k in self._cache: return self._cache[k]
        out = list(super().link(question, uid))
        for m in EMAIL.finditer(question):
            v = m.group(0).rstrip('.').replace("'", '')
            for t, c in (('Emails', 'Sender'), ('Users', 'Email'), ('Contacts', 'Email')):
                cols, rows, err = dbx.run(uid, "SELECT TOP 1 %s FROM s.%s WHERE %s = '%s'" % (c, t, c, v))
                if rows: out.append((m.start(), m.start() + len(v), t, c, rows[0][0], 'exact'))
        out = sorted(set(out))
        with self._clock:
            if len(self._cache) > 5000: self._cache.clear()
            self._cache[k] = out
        return out
def uncovered(links, sql):
    """Spans of the question that matched a real value exactly, where none of the matching values appears in the query."""
    if not sql: return []
    fs = L.fold(sql); spans = {}
    for a, b, t, c, v, how in links:
        if how == 'exact': spans.setdefault((a, b), []).append(v)
    return [vals[0] for (a, b), vals in sorted(spans.items()) if not any(L.fold(v).replace("'", "''") in fs for v in vals)]
ONE = re.compile(r"^\s*(how many|number of|count\b|montako|kuinka monta|kuinka moni|monessako)", re.I); PER = re.compile(r"\b(each|every|per|by|kussakin|jokaisessa|kohti|kunkin|maittain)\b", re.I)
_orig_candidate = L._candidate; _orig_answer = L.answer
def _candidate2(question, uid, cfg, linker, hints, second=False, llm=None, tag='A'):
    p = _orig_candidate(question, uid, cfg, linker, hints, second, llm, tag)
    if cfg.bare or not cfg.link or not getattr(cfg, 'cover', True) or p['kind'] != 'sql' or p.get('error'): return p
    llm = llm or L.llm_local; t0 = time.time()
    sysmsg = L.system_prompt(cfg.style, cfg.notes, cfg.bare, second)
    user = question + ('\n\nReal values in the database that match words in the question:\n' + '\n'.join(hints) if hints else '') + '\n\nCurrent user: UserID = %d' % uid
    def attempt(note):
        try: q = L.parse(llm(sysmsg, user + '\n\nYour previous query:\n%s\n\n%s' % (p['sql'], note)))
        except Exception: return None
        if q['kind'] != 'sql': return None
        q['sql'] = L.nfix(q['sql'])
        if L.guard(q['sql'], cfg.style): return None
        cols, rows, err = dbx.run(uid, q['sql'], L.ROWCAP)
        if err:
            fx = L.fix_phrases(q['sql']); cols, rows, err = dbx.run(uid, fx, L.ROWCAP); q['sql'] = fx
        if err: return None
        q.update(cols=cols, rows=rows, error=None); return q
    links = linker.link(question, uid); miss = uncovered(links, p['sql'])
    if miss:
        q = attempt('This query does not use these values from the question: %s. A value named in the question is normally a filter. Rewrite the query so that each of them is used in the right column, unless the question clearly does not ask for it.' % ', '.join("'%s'" % m for m in miss))
        took = bool(q) and len(uncovered(links, q['sql'])) < len(miss)
        p['steps'].append(dict(rung=4, what='retry: a value from the question was not used', changed=took))
        if took: q['steps'] = p['steps']; q['tag'] = tag; q['ms'] = p['ms']; p = q
    if ONE.search(question) and not PER.search(question) and p.get('rows') and len(p['rows']) > 1 and len(p['rows'][0]) == 1:
        q = attempt('The question asks for one number, but this query returned %d rows. Rewrite it so that it returns a single row with the number.' % len(p['rows']))
        took = bool(q) and len(q['rows'] or []) == 1
        p['steps'].append(dict(rung=4, what='retry: one number was asked, several rows came back', changed=took))
        if took: q['steps'] = p['steps']; q['tag'] = tag; q['ms'] = p['ms']; p = q
    p['ms'] = p.get('ms', 0) + int((time.time() - t0) * 1000)
    return p
def answer(question, uid, cfg, linker):
    r = _orig_answer(question, uid, cfg, linker)
    if cfg.bare or not cfg.link or not getattr(cfg, 'cover', True): return r
    miss = uncovered(linker.link(question, uid), r.get('sql')) if r.get('rows') is not None else []
    if miss and r['state'] in ('confident', 'single', 'unchecked', 'empty'):
        r['state'] = 'check'; r['steps'] = r['steps'] + [dict(rung=5, what='flagged: the query does not use ' + ', '.join("'%s'" % m for m in miss))]
    return r
L._candidate = _candidate2
