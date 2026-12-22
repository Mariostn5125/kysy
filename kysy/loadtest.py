"""Users per server with the full ladder on. Each simulated user asks questions one after another with no pause.
usage: loadtest.py [second|nosecond] -> results/load_<mode>.json"""
import sys, json, time, random, pathlib, statistics as st, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import ladder as L
if __import__('os').environ.get('KYSY_LLM_OPTS'): import tunables
V = pathlib.Path(__file__).parent; mode = sys.argv[1] if len(sys.argv) > 1 else 'second'
qs = [q for q in json.loads((V / 'questions2.json').read_text(encoding='utf-8')) if q['split'] == 'tune' and q['kind'] in ('answer', 'loose', 'finnish', 'typo')]
linker = L.Linker(); out = []
for users in (1, 2, 4, 8, 16):
    cfg = L.Cfg(second=(mode != 'nosecond'), max_inflight_second=(3 if mode == 'policy' else 99))
    R = random.Random(users); per = max(6, 48 // users)
    def user(k):
        res = []
        for q in R.sample(qs, per):
            t = time.time()
            try: r = L.answer(q['question'], q['uid'], cfg, linker); res.append((time.time() - t, r['state'], r.get('second')))
            except Exception as e: res.append((time.time() - t, 'error', False))
        return res
    t0 = time.time()
    with cf.ThreadPoolExecutor(users) as ex: allr = [x for lst in ex.map(user, range(users)) for x in lst]
    wall = time.time() - t0; lat = sorted(x[0] for x in allr)
    row = dict(users=users, questions=len(allr), median_s=round(st.median(lat), 2), p95_s=round(lat[int(len(lat) * .95) - 1], 2), per_minute=round(60 * len(allr) / wall, 1), errors=sum(1 for x in allr if x[1] == 'error'), with_second=sum(1 for x in allr if x[2]))
    out.append(row); print(json.dumps(row), flush=True)
(V / 'results' / ('load_%s%s.json' % (mode, __import__('os').environ.get('LOAD_SUFFIX', '')))).write_text(json.dumps(out))
print('LOAD_DONE')
