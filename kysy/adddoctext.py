"""One-off: s.DocText(@id) returns the stored text of a document, only if the asking user may see that document."""
import pymssql
import config as C
c = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user='sa', password=C.admin_password(), database=C.DB_NAME, autocommit=True); cur = c.cursor()
cur.execute("IF OBJECT_ID('s.DocText') IS NOT NULL DROP FUNCTION s.DocText")
cur.execute("CREATE FUNCTION s.DocText (@id int) RETURNS TABLE AS RETURN (SELECT c.ContentText FROM dbo.DocumentContents c WHERE c.DocumentID = @id AND EXISTS (SELECT 1 FROM s.Documents d WHERE d.DocumentID = c.DocumentID))")
cur.execute("GRANT SELECT ON s.DocText TO kysy_reader")
print('ok')
