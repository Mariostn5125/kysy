"""Database access for the search service: every query runs as the asking user through the permission views."""
import json, re, decimal, datetime as dt, pymssql
import config as C
def norm(v):
    if isinstance(v, (dt.date, dt.datetime)): return v.isoformat()[:10]
    if isinstance(v, (float, decimal.Decimal)):
        f = round(float(v), 2); return int(f) if f.is_integer() else f
    if isinstance(v, str): return v.strip()
    if isinstance(v, bool): return int(v)
    return v
def run(uid, sql, maxrows=5000, timeout=20):
    """(columns, rows, error). The session's user id is fixed read-only before the model's SQL runs."""
    try:
        conn = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user=C.READER, password=C.reader_password(), database=C.DB_NAME, timeout=timeout, login_timeout=10)
    except Exception as e:
        return None, None, 'connect: ' + repr(e)[:200]
    try:
        cur = conn.cursor()
        cur.execute("EXEC sp_set_session_context @key = N'uid', @value = %d, @read_only = 1", (int(uid),))
        cur.execute(sql)
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = [[norm(v) for v in r] for r in cur.fetchmany(maxrows + 1)]
        return cols, rows, None
    except Exception as e:
        m = re.search(r"b'(.*?)DB-Lib", repr(e), re.S)
        return None, None, (m.group(1) if m else repr(e))[:400]
    finally:
        conn.close()
def key(v): return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)
def compare(exp, got):
    """strict: same multiset of rows. lenient: every expected column is among the returned columns, same row count."""
    if exp is None or got is None: return False, False
    srt = lambda rows: sorted(key(sorted(map(key, r))) for r in rows)
    strict = len(exp) == len(got) and srt(exp) == srt(got)
    lenient = strict
    if not strict and len(exp) == len(got) and exp and got and len(got[0]) >= len(exp[0]):
        gcols = [sorted(key(r[i]) for r in got) for i in range(len(got[0]))]
        lenient = all(sorted(key(r[i]) for r in exp) in gcols for i in range(len(exp[0])))
    return strict, lenient
def same_result(a, b):
    """Do two result sets say the same thing? Either may carry extra columns."""
    if a is None or b is None: return False
    if not a and not b: return True
    if len(a) != len(b): return False
    return compare(a, b)[1] or compare(b, a)[1]
