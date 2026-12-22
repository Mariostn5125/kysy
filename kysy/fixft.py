import sys, pathlib, pymssql
sys.path.insert(0, str(pathlib.Path(__file__).parent)); import schema as S, config as C
c = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user='sa', password=C.admin_password(), database=C.DB_NAME, autocommit=True); cur = c.cursor()
cur.execute("IF OBJECT_ID('s.DocumentContents') IS NOT NULL DROP VIEW s.DocumentContents"); cur.execute("IF OBJECT_ID('leg.DOK_SISALTO') IS NOT NULL DROP VIEW leg.DOK_SISALTO")
for st in ('s', 'leg'):
    cur.execute("IF OBJECT_ID('%s') IS NOT NULL DROP FUNCTION %s" % (S.FT[st], S.FT[st])); cur.execute(S.fn_sql(st))
print('ok')
