"""Show the screens without a database or a model: serves ui.html with canned answers.
usage: python tools/preview_ui.py [port]     then open http://127.0.0.1:8099/
Every person, company, document and number in here is made up for the preview. Nothing is searched."""
import sys, json, time, pathlib
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
APP = pathlib.Path(__file__).resolve().parent.parent / 'kysy'
USERS = [dict(id=88, name='Erik Mattila', title='Director', clearance='Top secret', visible=299993),
         dict(id=382, name='Laura Väisänen', title='Lead engineer', clearance='Secret', visible=111894),
         dict(id=395, name='Teemu Laitinen', title='Lead engineer', clearance='Confidential', visible=55413),
         dict(id=127, name='Teemu Lehtonen', title='Buyer', clearance='Internal', visible=15856)]
ROWS = [['C-014402', 'Supply contract, hull section welding', 'Vesanto Steel Oy', 'Approved', '2026-11-12'], ['C-014377', 'Framework agreement, hydraulic units', 'Lumikko Machinery Oy', 'Approved', '2026-10-30'],
        ['C-014310', 'Subcontract, electrical installation deck 4', 'Pohjanranta Sähkö Oy', 'In review', '2026-10-02'], ['C-013982', 'Delivery contract, propulsion shaft line', 'Harjula Marine Oy', 'Approved', '2026-09-17'],
        ['C-013911', 'Service agreement, crane maintenance', 'Kaarna Lifting Oy', 'Approved', '2026-08-21'], ['C-013820', 'Supply contract, insulation panels', 'Routa Insulation Oy', 'Draft', '2026-07-05'],
        ['C-013577', 'Amendment 2, hull section welding', 'Vesanto Steel Oy', 'Approved', '2026-05-14'], ['C-013498', 'Purchase contract, HVAC ducting', 'Tuulenpesä HVAC Oy', 'Superseded', '2026-03-28'],
        ['C-013301', 'Supply contract, deck coatings', 'Routa Insulation Oy', 'Approved', '2026-02-11'], ['C-013120', 'Framework agreement, fasteners', 'Lumikko Machinery Oy', 'Approved', '2026-01-19']]
SQL = "SELECT d.DocumentNumber, d.Title, c.Name AS Customer\nFROM s.Documents d JOIN s.Projects p ON p.ProjectID = d.ProjectID JOIN s.Companies c ON c.CompanyID = p.CustomerID\nJOIN s.SearchText('\"penalty for delay\"') t ON t.DocumentID = d.DocumentID\nWHERE d.DocTypeName = 'Contract'"
LOG = [dict(id='a1', handled=False, t='2026-12-09 10:14:02', q='drawings for sanna nieminen', user='Laura Väisänen', why='check', state='check', note='', ms=10200),
       dict(id='a2', handled=False, t='2026-12-09 10:11:40', q='what was delivered to Tornio Metalli Oyj on paper', user='Erik Mattila', why='down', state='confident', note='missing the 2024 deliveries', ms=3100),
       dict(id='a3', handled=True, t='2026-12-09 09:58:13', q='delete all drafts', user='Teemu Lehtonen', why='refused', state='refused', note='', ms=400)]
def answer(q):
    base = dict(id='a%d' % int(time.time() * 1000), ms=2900, cloud_used=False, hints=["customer: 'Vesanto Steel Oy'"], sql=SQL, alt_sql=SQL.replace('d.Title, ', 'd.Title, d.StatusName, '), near=[], added_columns=2)
    ql = q.lower()
    if 'delete' in ql or 'drop' in ql: return dict(base, state='refused', summary='', columns=None, rows=None, total_rows=None, steps=[dict(what='guard: change request refused')], sql=None, alt_sql=None, hints=[], ms=300)
    if 'nieminen' in ql:
        i = ql.index('sanna nieminen') if 'sanna nieminen' in ql else 0
        return dict(base, state='check', summary='Drawings whose owner is Sanna Niemi.', columns=['DocumentNumber', 'Title', 'Customer', 'Status', 'Modified'], rows=ROWS[:3], total_rows=3, ms=10200,
                    steps=[dict(what='values recognised', n=1), dict(what='query written'), dict(what='second attempt disagreed')],
                    near=[dict(typed='sanna nieminen', value='Hanna Nieminen', kind='person', start=i, end=i + 14), dict(typed='sanna nieminen', value='Sanna Niemi', kind='person', start=i, end=i + 14)])
    return dict(base, state='confident', summary='Contracts whose text mentions "penalty for delay", listed with the customer of each contract.', columns=['DocumentNumber', 'Title', 'Customer', 'Status', 'Modified'], rows=ROWS, total_rows=42,
                steps=[dict(what='values recognised', n=0), dict(what='query written'), dict(what='second attempt agreed')])
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype='application/json'):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(code); self.send_header('Content-Type', ctype + '; charset=utf-8'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/': return self.send(200, (APP / 'ui.html').read_bytes(), 'text/html')
        if u.path.startswith('/fonts/'):
            f = APP / 'fonts' / pathlib.PurePosixPath(u.path).name
            return self.send(200, f.read_bytes(), 'font/woff2') if f.is_file() else self.send(404, dict(error='not found'))
        if u.path == '/api/users': return self.send(200, dict(users=USERS, cloud_available=False))
        if u.path == '/api/status': return self.send(200, dict(model='preview, no model', model_up=True, vram=[12900, 16376], inflight=0, cloud=False, docs=300000))
        if u.path == '/api/busy': return self.send(200, dict(inflight=1))
        if u.path == '/api/history': return self.send(200, dict(recent=['contracts that mention penalty for delay', 'drawings for sanna nieminen', 'which customers have more than 5 projects'], saved=['documents waiting for my approval']))
        if u.path == '/api/suggest':
            w = q.get('q', ''); return self.send(200, dict(items=[dict(value='Vesanto Steel Oy', kind='customer', start=max(0, len(w) - 3))] if w.lower().endswith('ves') else []))
        if u.path == '/api/doc': return self.send(200, dict(number=q.get('number'), title='Supply contract, hull section welding', type='Contract', format='pdf', customer='Vesanto Steel Oy', project='2214', project_name='Hull block 7', owner='Teemu Laitinen', phase='Approved',
                                                            version='C', approved='2026-11-12', security='Internal', created='2026-09-01', snippet='...the Supplier shall pay a penalty for delay of 0.5 % of the contract price for each full week, up to a maximum of 7.5 %...', terms=['penalty for delay'],
                                                            text='SUPPLY CONTRACT. 1. Scope. The Supplier delivers the welded hull sections listed in appendix 1. 2. Delivery time. The sections are delivered to the yard in weeks 14 to 22.'))
        if u.path == '/api/quality': return self.send(200, dict(n=25, good=19, flagged=3, down=1, up=6, median_ms=2900, review=LOG, open=2))
        if u.path == '/api/review':
            x = next((x for x in LOG if x['id'] == q.get('id')), None)
            return self.send(200, dict(x, rows=3, feedback='no' if x['why'] == 'down' else None, summary='Drawings whose owner is Sanna Niemi.', near=['Hanna Nieminen', 'Sanna Niemi'], flag='', steps=['values recognised', 'query written', 'second attempt disagreed'], hints=["person: 'Sanna Niemi'"], sql=SQL, alt_sql=SQL + '\n  AND d.OwnerName = N\'Sanna Niemi\'')) if x else self.send(404, dict(error='not found'))
        self.send(404, dict(error='not found'))
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))).decode('utf-8'))
        if self.path == '/api/ask': time.sleep(1.2); return self.send(200, answer(str(d.get('question', ''))))
        self.send(200, dict(ok=True, saved=[]))
if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8099
    print('preview on http://127.0.0.1:%d/  (canned answers, nothing is searched)' % port, flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), H).serve_forever()
