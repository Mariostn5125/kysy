"""Generate the demo document-management database DocVault on SQL Server Express. Deterministic (seed 7)."""
import sys, time, random, datetime as dt, pathlib, pymssql
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import schema as S, config as C
R = random.Random(7)
SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
N_DOC = int(300000 * SCALE); N_PROJ = max(60, int(3000 * SCALE)); N_COMP = max(200, int(2000 * SCALE)); N_USER = 400; N_ITEM = max(3000, int(60000 * SCALE))
sa = C.admin_password(); ro = C.reader_password()
c = pymssql.connect(server=C.DB_HOST, port=C.DB_PORT, user='sa', password=sa, autocommit=True, timeout=1800); cur = c.cursor()
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
cur.execute("IF DB_ID('DocVault') IS NOT NULL BEGIN ALTER DATABASE DocVault SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE DocVault; END")
cur.execute("CREATE DATABASE DocVault"); cur.execute("ALTER DATABASE DocVault SET RECOVERY SIMPLE"); cur.execute("USE DocVault")
for st in S.TABLES.split(';\n'):
    if st.strip(): cur.execute(st)
def load(table, rows):
    t = time.time()
    fx = lambda v: dt.datetime(v.year, v.month, v.day) if type(v) is dt.date else v
    for i in range(0, len(rows), 20000):
        c.bulk_copy('dbo.' + table, [tuple(fx(v) for v in r) for r in rows[i:i + 20000]], tablock=True)
    log(table, len(rows), '%.0fs' % (time.time() - t))
D0 = dt.date(2015, 1, 1); D1 = dt.date(2026, 11, 20); SPAN = (D1 - D0).days
def rdate(a=0, b=SPAN): return D0 + dt.timedelta(days=R.randint(a, b))
def after(d, lo=1, hi=200): return min(D1, d + dt.timedelta(days=R.randint(lo, hi)))
FIRST = ['Sanna', 'Mikko', 'Liisa', 'Antti', 'Päivi', 'Jukka', 'Tiina', 'Ville', 'Kaisa', 'Petri', 'Hanna', 'Timo', 'Riitta', 'Janne', 'Anu', 'Marko', 'Elina', 'Sami', 'Outi', 'Lauri', 'Minna', 'Juha', 'Heidi', 'Olli', 'Laura', 'Erik', 'Anna', 'Lars', 'Katarzyna', 'Jan', 'Ingrid', 'Markus', 'Sofia', 'Tomasz', 'Kristiina', 'Pekka', 'Aino', 'Eero', 'Noora', 'Teemu']
LAST = ['Nieminen', 'Laine', 'Korhonen', 'Virtanen', 'Mäkinen', 'Heikkinen', 'Koskinen', 'Järvinen', 'Lehtonen', 'Saarinen', 'Salminen', 'Heinonen', 'Niemi', 'Kinnunen', 'Salonen', 'Turunen', 'Laitinen', 'Tuominen', 'Rantanen', 'Karjalainen', 'Jokinen', 'Mattila', 'Savolainen', 'Lahtinen', 'Ahonen', 'Lindqvist', 'Johansson', 'Nowak', 'Berg', 'Hämäläinen', 'Pitkänen', 'Räsänen', 'Kärkkäinen', 'Väisänen', 'Öhman', 'Schmidt', 'Andersen', 'Kowalski', 'Tamm', 'Hakala']
def people(n):
    seen, out = set(), []
    while len(out) < n:
        nm = R.choice(FIRST) + ' ' + R.choice(LAST)
        if nm in seen: nm = R.choice(FIRST) + ' ' + R.choice(LAST) + '-' + R.choice(LAST)
        if nm not in seen: seen.add(nm); out.append(nm)
    return out
def ascii_(s): return s.lower().translate(str.maketrans('äöåé', 'aoae')).replace(' ', '.').replace('-', '')
CITIES = {'Finland': ['Kemi', 'Tornio', 'Vaasa', 'Imatra', 'Lappeenranta', 'Kotka', 'Oulu', 'Tampere', 'Pori', 'Rauma', 'Kuopio', 'Sotkamo', 'Kokkola', 'Jyväskylä', 'Lahti', 'Turku', 'Espoo', 'Äänekoski', 'Varkaus', 'Harjavalta'], 'Sweden': ['Luleå', 'Gävle', 'Sundsvall', 'Västerås', 'Göteborg', 'Kiruna'], 'Norway': ['Bergen', 'Trondheim', 'Narvik'], 'Germany': ['Hamburg', 'Duisburg', 'Leipzig', 'Mannheim'], 'Poland': ['Gdańsk', 'Katowice', 'Wrocław'], 'Estonia': ['Tallinn', 'Tartu', 'Narva'], 'Netherlands': ['Rotterdam', 'Eindhoven']}
COUNTRIES = ['Finland'] * 12 + ['Sweden'] * 3 + ['Norway', 'Germany', 'Germany', 'Poland', 'Estonia', 'Netherlands']
INDUSTRY = ['Pulp and paper', 'Mining', 'Chemicals', 'Energy', 'Food processing', 'Steel', 'Water treatment', 'Marine', 'Bioproducts', 'Machinery']
STEM = {'Pulp and paper': ['Paper', 'Pulp', 'Kartonki', 'Sellu', 'Fibre'], 'Mining': ['Mining', 'Kaivos', 'Minerals', 'Malmi'], 'Chemicals': ['Chemicals', 'Kemia', 'Polymers'], 'Energy': ['Energia', 'Power', 'Lämpö', 'Voima'], 'Food processing': ['Foods', 'Meijeri', 'Leipomo'], 'Steel': ['Steel', 'Teräs', 'Metalli'], 'Water treatment': ['Vesi', 'Water', 'Aqua'], 'Marine': ['Marine', 'Shipyard', 'Telakka'], 'Bioproducts': ['Bioproducts', 'Biotuote', 'Biofuel'], 'Machinery': ['Konepaja', 'Engineering', 'Machinery', 'Tekniikka']}
SUFFIX = {'Finland': ['Oy', 'Oy', 'Oyj', 'Oy Ab'], 'Sweden': ['AB'], 'Norway': ['AS'], 'Germany': ['GmbH', 'AG'], 'Poland': ['Sp. z o.o.'], 'Estonia': ['OÜ', 'AS'], 'Netherlands': ['B.V.']}
PLANTKIND = {'Pulp and paper': ['mill', 'paper mill', 'board mill'], 'Mining': ['mine', 'concentrator'], 'Chemicals': ['plant', 'works'], 'Energy': ['power plant', 'heating plant'], 'Food processing': ['factory', 'dairy'], 'Steel': ['works', 'steel works'], 'Water treatment': ['waterworks', 'treatment plant'], 'Marine': ['shipyard', 'terminal'], 'Bioproducts': ['biorefinery', 'mill'], 'Machinery': ['workshop', 'factory']}
# ---- companies, contacts, plants
comps, seen = [], set()
for i in range(1, N_COMP + 1):
    typ = 'Customer' if i <= N_COMP * .7 else ('Supplier' if i <= N_COMP * .9 else 'Subcontractor')
    co = R.choice(COUNTRIES); city = R.choice(CITIES[co]); ind = R.choice(INDUSTRY)
    while True:
        nm = '%s %s %s' % (R.choice([city, city, R.choice(LAST), R.choice(['Nordic', 'Pohjolan', 'Arctic', 'Baltic', 'Botnia', 'Saimaa', 'Lapland', 'Karelia'])]), R.choice(STEM[ind]), R.choice(SUFFIX[co]))
        if nm not in seen: break
        nm = nm + ' ' + str(R.randint(2, 9))
        if nm not in seen: break
    seen.add(nm)
    comps.append((i, nm, '%07d-%d' % (R.randint(1000000, 9999999), R.randint(0, 9)), co, city, ind, typ, R.random() > .07))
load('Companies', comps)
customers = [x for x in comps if x[6] == 'Customer']; suppliers = [x for x in comps if x[6] != 'Customer']
contacts, cid = [], 0
comp_contacts = {}
for x in comps:
    for nm in people(R.randint(1, 3)):
        cid += 1; contacts.append((cid, x[0], nm, ascii_(nm) + '@' + ascii_(x[1].split()[0]) + '.example', '+358 %d %07d' % (R.randint(40, 50), R.randint(0, 9999999)), R.choice(['Project engineer', 'Purchasing manager', 'Maintenance manager', 'Plant manager', 'Design engineer', 'Quality manager'])))
        comp_contacts.setdefault(x[0], []).append(cid)
load('Contacts', contacts)
plants, pid = [], 0; comp_plants = {}
for x in customers:
    for k in range(R.choice([0, 1, 1, 1, 2])):
        pid += 1; city = x[4] if k == 0 else R.choice(CITIES[x[3]])
        plants.append((pid, x[0], '%s %s' % (city, R.choice(PLANTKIND[x[5]])), city, x[3])); comp_plants.setdefault(x[0], []).append(pid)
load('Plants', plants)
# ---- users, groups
DEPTS = ['Mechanical design', 'Process design', 'Electrical and automation', 'Piping design', 'Structural design', 'Project management', 'Quality', 'Sales', 'Purchasing', 'Documentation', 'Management', 'IT']
load('Departments', [(i + 1, d) for i, d in enumerate(DEPTS)])
unames = people(N_USER); users = []
for i, nm in enumerate(unames, 1):
    dep = R.choices(range(1, 13), weights=[20, 12, 12, 14, 8, 8, 5, 5, 4, 5, 3, 4])[0]
    cl = R.choices([1, 2, 3, 4], weights=[45, 35, 15, 5])[0] if dep != 11 else 4
    title = {6: 'Project manager', 7: 'Quality engineer', 8: 'Sales manager', 9: 'Buyer', 10: 'Document controller', 11: 'Director', 12: 'System administrator'}.get(dep, R.choice(['Design engineer', 'Senior design engineer', 'Lead engineer', 'Designer']))
    users.append((i, ascii_(nm).replace('.', '')[:20] + str(i), nm, ascii_(nm) + '@insinoori.example', dep, title, cl, R.random() > .06, R.choice(['fi', 'fi', 'fi', 'en', 'sv'])))
load('Users', users)
groups = [(i + 1, d + ' team') for i, d in enumerate(DEPTS)] + [(13 + i, 'Customer team %s' % chr(65 + i)) for i in range(14)] + [(27, 'All employees'), (28, 'Trainees'), (29, 'External consultants'), (30, 'Quality auditors')]
load('Groups', groups)
gm = set()
for u in users:
    gm.add((u[4], u[0]))
    if R.random() < .85: gm.add((27, u[0]))
    for g in R.sample(range(13, 27), R.choice([0, 1, 1, 2, 3])): gm.add((g, u[0]))
    if R.random() < .05: gm.add((30, u[0]))
load('GroupMembers', sorted(gm))
load('SecurityClasses', [(0, '-', 'Public'), (1, 'IV', 'Restricted'), (2, 'III', 'Confidential'), (3, 'II', 'Secret'), (4, 'I', 'Top secret')])
managers = [u[0] for u in users if u[4] == 6] or [1]
# ---- projects
PKIND = ['modernisation', 'expansion', 'new line', 'maintenance shutdown', 'feasibility study', 'pump station upgrade', 'piping replacement', 'automation upgrade', 'heat recovery', 'storage tank project', 'safety improvements', 'debottlenecking']
projects, prights, pmembers = [], [], []
for i in range(1, N_PROJ + 1):
    cu = R.choice(customers); pl = R.choice(comp_plants[cu[0]]) if comp_plants.get(cu[0]) else None
    sd = rdate(0, SPAN - 60); st = R.choices(['Active', 'Completed', 'On hold', 'Cancelled'], weights=[30, 58, 7, 5])[0]
    if (D1 - sd).days > 900 and st == 'Active': st = 'Completed'
    ed = after(sd, 60, 700) if st in ('Completed', 'Cancelled') else None
    place = next((p[2] for p in plants if p[0] == pl), cu[4]) if pl else cu[4]
    projects.append((i, 'P-%d-%04d' % (sd.year, i), '%s %s' % (place, R.choice(PKIND)), cu[0], pl, R.choice(managers), st, sd, ed, round(R.uniform(8, 900) * 1000, 2)))
    gs = set(R.sample(range(13, 27), R.choice([1, 1, 2]))) | {11}
    if R.random() < .12: gs.add(27)
    if R.random() < .5: gs.add(R.randint(1, 5))
    for g in gs: prights.append((i, g, True, R.random() < .9, g != 27 and R.random() < .7, g == 11))
    for u in R.sample(range(1, N_USER + 1), R.randint(2, 7)): pmembers.append((i, u, R.choice(['Lead designer', 'Designer', 'Checker', 'Project engineer', 'Document controller'])))
load('Projects', projects); load('ProjectRights', sorted(set(prights))); load('ProjectMembers', sorted(set(pmembers), key=lambda r: (r[0], r[1])))
cur.execute("INSERT INTO UserProject SELECT DISTINCT gm.UserID, pr.ProjectID FROM ProjectRights pr JOIN GroupMembers gm ON gm.GroupID = pr.GroupID WHERE pr.CanRead = 1")
cur.execute("INSERT INTO UserProject SELECT pm.UserID, pm.ProjectID FROM ProjectMembers pm WHERE NOT EXISTS (SELECT 1 FROM UserProject up WHERE up.UserID = pm.UserID AND up.ProjectID = pm.ProjectID)")
# ---- lookups
DT = [('Drawing', 'Technical'), ('3D model', 'Technical'), ('Assembly drawing', 'Technical'), ('P&ID', 'Technical'), ('Datasheet', 'Technical'), ('Parts list', 'Technical'), ('Calculation', 'Technical'), ('Specification', 'Technical'), ('Report', 'Office'), ('Meeting minutes', 'Office'), ('Contract', 'Commercial'), ('Offer', 'Commercial'), ('Order', 'Commercial'), ('Invoice', 'Commercial'), ('Email', 'Correspondence'), ('Letter', 'Correspondence'), ('Photo', 'Media'), ('Video', 'Media'), ('Manual', 'Office'), ('Certificate', 'Quality'), ('Inspection record', 'Quality'), ('Quality instruction', 'Quality'), ('Welding procedure', 'Quality'), ('Schedule', 'Office')]
load('DocumentTypes', [(i + 1, n, cgy) for i, (n, cgy) in enumerate(DT)])
FF = [('dwg', 'AutoCAD drawing', 'AutoCAD'), ('dgn', 'MicroStation design file', 'MicroStation'), ('sldprt', 'SolidWorks part', 'SolidWorks'), ('sldasm', 'SolidWorks assembly', 'SolidWorks'), ('slddrw', 'SolidWorks drawing', 'SolidWorks'), ('ipt', 'Inventor part', 'Inventor'), ('pdf', 'PDF document', 'Adobe Acrobat'), ('docx', 'Word document', 'Microsoft Word'), ('xlsx', 'Excel workbook', 'Microsoft Excel'), ('pptx', 'PowerPoint presentation', 'Microsoft PowerPoint'), ('msg', 'Outlook message', 'Microsoft Outlook'), ('jpg', 'JPEG image', 'Photo viewer'), ('mp4', 'MP4 video', 'Media player'), ('dxf', 'DXF exchange file', 'AutoCAD'), ('step', 'STEP 3D model', 'CAD neutral'), ('txt', 'Text file', 'Notepad')]
load('FileFormats', [(i + 1, *f) for i, f in enumerate(FF)])
TYPEFMT = {1: [1, 1, 2, 5, 7, 14], 2: [3, 4, 6, 15], 3: [1, 4, 5, 7], 4: [1, 2, 7], 5: [7, 9, 8], 6: [9, 7], 7: [9, 7, 8], 8: [8, 7], 9: [8, 7, 10], 10: [8, 7], 11: [7, 8], 12: [7, 8, 9], 13: [7], 14: [7], 15: [11], 16: [8, 7], 17: [12], 18: [13], 19: [7, 8], 20: [7], 21: [7, 9], 22: [8, 7], 23: [7, 8], 24: [9, 7]}
DISC = ['Mechanical', 'Piping', 'Process', 'Electrical', 'Automation', 'Structural', 'HVAC', 'Civil', 'General']
load('Disciplines', [(i + 1, d) for i, d in enumerate(DISC)])
load('WorkflowPhases', [(1, 'In progress', 1), (2, 'Inspection', 2), (3, 'Accepted', 3), (4, 'Finished', 4), (5, 'Obsolete', 5)])
INFOF = [('Drawing scale', 'text'), ('Sheet size', 'text'), ('Customer document number', 'text'), ('Equipment tag', 'text'), ('Contract value EUR', 'number'), ('Valid until', 'date'), ('Design pressure bar', 'number'), ('Design temperature C', 'number'), ('Supplier reference', 'text'), ('Retention years', 'number')]
load('InfoFields', [(i + 1, n, t) for i, (n, t) in enumerate(INFOF)])
TAGS = ['urgent', 'as-built', 'for approval', 'superseded', 'customer comment', 'safety critical', 'ATEX', 'spare parts', 'warranty', 'pressure equipment', 'stainless', 'acid-proof', 'site survey', 'commissioning', 'FAT', 'SAT', 'welding', 'NDT', 'painting', 'insulation', 'lifting plan', 'maintenance', 'hold', 'revision cloud', 'vendor data', 'budget', 'change request', 'claim', 'handover', 'training']
load('Tags', [(i + 1, t) for i, t in enumerate(TAGS)])
# ---- items
STD = [('Hex bolt', 'Fastener', ['M8x30', 'M10x40', 'M12x50', 'M16x60', 'M20x80', 'M24x100'], ['8.8', 'A2-70', 'A4-80'], 'ISO 4017'), ('Hex nut', 'Fastener', ['M8', 'M10', 'M12', 'M16', 'M20', 'M24'], ['8', 'A2-70', 'A4-80'], 'ISO 4032'), ('Washer', 'Fastener', ['M8', 'M10', 'M12', 'M16', 'M20', 'M24'], ['Steel', 'A2', 'A4'], 'ISO 7089'), ('Flange', 'Flange', ['DN25', 'DN50', 'DN80', 'DN100', 'DN150', 'DN200', 'DN300'], ['P265GH', 'EN 1.4404', 'EN 1.4301'], 'EN 1092-1'), ('Gasket', 'Gasket', ['DN25', 'DN50', 'DN80', 'DN100', 'DN150', 'DN200', 'DN300'], ['Graphite', 'PTFE', 'EPDM'], 'EN 1514-1'), ('Pipe elbow 90', 'Pipe fitting', ['DN25', 'DN50', 'DN80', 'DN100', 'DN150', 'DN200'], ['P235GH', 'EN 1.4404'], 'EN 10253'), ('Pipe tee', 'Pipe fitting', ['DN25', 'DN50', 'DN80', 'DN100', 'DN150'], ['P235GH', 'EN 1.4404'], 'EN 10253'), ('Ball bearing', 'Bearing', ['6204', '6206', '6208', '6210', '6312'], ['Steel'], 'ISO 15'), ('O-ring', 'Seal', ['20x3', '30x3', '50x4', '80x5'], ['NBR', 'FKM', 'EPDM'], 'ISO 3601'), ('Parallel key', 'Machine element', ['8x7x40', '10x8x50', '14x9x70'], ['C45'], 'DIN 6885')]
OWN = [('Centrifugal pump', 'Pump'), ('Dosing pump', 'Pump'), ('Screw conveyor', 'Conveyor'), ('Belt conveyor', 'Conveyor'), ('Agitator', 'Agitator'), ('Storage tank', 'Tank'), ('Pressure vessel', 'Tank'), ('Heat exchanger', 'Heat exchanger'), ('Gearbox', 'Drive'), ('Electric motor', 'Drive'), ('Control valve', 'Valve'), ('Ball valve', 'Valve'), ('Gate valve', 'Valve'), ('Filter unit', 'Filter'), ('Pipe support', 'Support'), ('Platform', 'Steel structure'), ('Ladder', 'Steel structure'), ('Hopper', 'Tank'), ('Fan', 'Fan'), ('Shaft', 'Machine part'), ('Bracket', 'Machine part'), ('Cover plate', 'Machine part'), ('Frame', 'Steel structure'), ('Manhole', 'Tank accessory'), ('Nozzle', 'Tank accessory')]
OWNMAT = ['S355J2', 'S235JR', 'EN 1.4404', 'EN 1.4301', 'EN 1.4462', 'P265GH', 'Aluminium', 'Cast iron', 'Hardox 400']
items, iid, stdids, asmids, partids = [], 0, [], [], []
n_std = int(N_ITEM * .2)
while len(stdids) < n_std:
    nm, cat, sizes, mats, std = R.choice(STD); iid += 1
    items.append((iid, 'STD-%06d' % iid, '%s %s' % (nm, R.choice(sizes)), cat, R.choice(mats), std, True, 'pcs', round(R.uniform(.01, 25), 2), R.choice(suppliers)[0], 'Released')); stdids.append(iid)
while iid < N_ITEM:
    nm, cat = R.choice(OWN); iid += 1; asm = R.random() < .3
    size = R.choice(['', ' %d kW' % R.choice([4, 7, 11, 15, 22, 37, 55, 75, 110]), ' DN%d' % R.choice([50, 80, 100, 150, 200, 300, 600]), ' %d m3' % R.choice([1, 5, 10, 25, 50, 100]), ' type %s' % R.choice('ABCDEF')])
    items.append((iid, ('A-' if asm else 'N-') + '%06d' % iid, nm + size + (' assembly' if asm else ''), cat, None if asm else R.choice(OWNMAT), None, False, 'pcs', round(R.uniform(.5, 4000), 2), R.choice(suppliers)[0] if R.random() < .25 else None, R.choices(['Released', 'In design', 'Obsolete'], weights=[75, 18, 7])[0]))
    (asmids if asm else partids).append(iid)
load('Items', items)
structs, sid = [], 0
for a in asmids:
    kids = set(R.sample(partids, R.randint(2, 8))) | set(R.sample(stdids, R.randint(2, 10)))
    if R.random() < .25: kids |= {x for x in R.sample(asmids, 2) if x > a}
    for pos, k in enumerate(sorted(kids), 1):
        sid += 1; structs.append((sid, a, k, float(R.choice([1, 1, 1, 2, 2, 4, 4, 6, 8, 12, 16, 24])), pos * 10))
load('Structures', structs)
load('StructureFreezes', [(i + 1, a, 'F%d' % R.randint(1, 5), rdate(), R.randint(1, N_USER)) for i, a in enumerate(R.sample(asmids, len(asmids) // 4))])
load('ErpItems', [(x[0], 'ERP%07d' % (x[0] * 7 % 9999991), rdate()) for x in items if R.random() < .55])
# ---- documents
weights = [R.paretovariate(1.3) for _ in projects]; pick_proj = R.choices(range(1, N_PROJ + 1), weights=weights, k=N_DOC)
proj = {p[0]: p for p in projects}
folders, fid, pfold = [], 0, {}
for p in projects:
    for nm in ['Drawings', 'Calculations', 'Correspondence', 'Commercial', 'Quality', 'Photos']:
        fid += 1; folders.append((fid, None, nm, p[0])); pfold[(p[0], nm)] = fid
load('Folders', folders)
FOLD = {'Technical': 'Drawings', 'Office': 'Calculations', 'Commercial': 'Commercial', 'Correspondence': 'Correspondence', 'Media': 'Photos', 'Quality': 'Quality'}
EQUIP = ['Pump', 'Dosing pump', 'Heat exchanger', 'Storage tank', 'Screw conveyor', 'Belt conveyor', 'Agitator', 'Compressor', 'Valve station', 'Pipe bridge', 'Boiler', 'Filter unit', 'Cooling tower', 'Reactor', 'Evaporator', 'Scrubber', 'Platform', 'Electrical room', 'Control cabinet', 'Lime kiln', 'Pressure vessel', 'Fan']
KIND = {1: ['general arrangement', 'detail drawing', 'layout', 'foundation drawing', 'isometric'], 2: ['3D model'], 3: ['assembly drawing'], 4: ['P&ID'], 5: ['datasheet'], 6: ['parts list'], 7: ['strength calculation', 'pressure drop calculation', 'heat balance'], 8: ['technical specification', 'painting specification'], 9: ['inspection report', 'site visit report', 'monthly report'], 10: ['meeting minutes', 'kick-off meeting minutes'], 11: ['supply contract', 'maintenance contract', 'frame agreement'], 12: ['offer', 'budget offer'], 13: ['purchase order'], 14: ['invoice'], 15: ['email'], 16: ['letter'], 17: ['site photo'], 18: ['commissioning video'], 19: ['operation manual', 'maintenance manual'], 20: ['material certificate', 'CE declaration'], 21: ['pressure test record', 'weld inspection record'], 22: ['quality instruction'], 23: ['welding procedure specification'], 24: ['project schedule']}
TW = [22, 7, 7, 4, 5, 4, 4, 3, 5, 5, 2, 3, 3, 3, 7, 1, 5, 1, 2, 2, 2, 1, 1, 1]
docs, vers, info, wh, deliv, emails, contents, audit, dtags, itemdocs, remind, qreads, qdist, links, assigns = [], [], [], [], [], [], [], [], [], [], [], [], [], [], []
vid = whid = dlid = emid = auid = rmid = asid = 0
PHR_EN = ['radiographic inspection of welds', 'pressure test at %d bar' % 16, 'ATEX zone 2', 'surface treatment C5-M', 'hot work permit required', 'explosion relief panel', 'acid-proof steel', 'vibration measurement', 'liquid penetrant testing', 'frequency converter', 'emergency stop circuit', 'cathodic protection', 'thermal insulation 100 mm', 'lifting lugs', 'drain valve', 'safety valve set pressure', 'corrosion allowance 3 mm', 'noise level below 85 dB', 'mechanical seal', 'stress relief heat treatment', 'warranty period 24 months', 'penalty for delay', 'spare parts list', 'factory acceptance test', 'site acceptance test', 'hydrostatic test', 'earthing bar', 'cable tray', 'fire protection', 'operating temperature']
PHR_FI = ['painekoe', 'hitsausliitokset tarkastetaan radiografisesti', 'pintakäsittely', 'haponkestävä teräs', 'tulityölupa', 'takuuaika 24 kuukautta', 'viivästyssakko', 'varaosaluettelo', 'käyttöönottotarkastus', 'turvaventtiili', 'lämpöeristys', 'tehdastesti', 'nostokorvakkeet', 'värähtelymittaus', 'maadoituskisko']
SENT_EN = ['The supplier shall deliver the equipment according to the technical specification.', 'All dimensions are in millimetres unless otherwise stated.', 'The customer approves the documents before manufacturing starts.', 'Materials shall have 3.1 certificates.', 'Installation is carried out during the maintenance shutdown.', 'The design follows the plant standards of the customer.', 'Deviations shall be reported to the project manager.', 'This document replaces the earlier version.']
SENT_FI = ['Toimittaja toimittaa laitteet teknisen erittelyn mukaisesti.', 'Kaikki mitat ovat millimetreinä, ellei toisin mainita.', 'Asiakas hyväksyy dokumentit ennen valmistuksen aloittamista.', 'Asennus tehdään huoltoseisokin aikana.', 'Poikkeamat ilmoitetaan projektipäällikölle.']
uclear = {u[0]: u[6] for u in users}
t0 = time.time()
for did in range(1, N_DOC + 1):
    p = proj[pick_proj[did - 1]]; ty = R.choices(range(1, 25), weights=TW)[0]; cat = DT[ty - 1][1]
    disc = R.choice([1, 1, 2, 2, 3, 4, 5, 6, 7, 8]) if cat == 'Technical' else 9
    eq = R.choice(EQUIP); tag = '%s-%d' % (eq[0] if eq != 'Heat exchanger' else 'E', R.randint(100, 9999))
    title = '%s %s %s' % (eq, tag, R.choice(KIND[ty])) if cat in ('Technical', 'Quality') or ty in (9, 19) else '%s, %s' % (R.choice(KIND[ty]).capitalize(), p[2])
    cd = after(p[7], 0, 500); owner = R.randint(1, N_USER)
    cl = R.choices([0, 1, 2, 3, 4], weights=[10, 55, 27, 6.5, 1.5])[0] if cat != 'Commercial' else R.choices([1, 2, 3, 4], weights=[20, 55, 20, 5])[0]
    lang = R.choice(['fi', 'fi', 'en', 'en', 'en', 'sv']) if cat != 'Technical' else R.choice(['en', 'en', 'fi'])
    nv = R.choices([1, 2, 3, 4, 5, 6], weights=[38, 27, 17, 10, 5, 3])[0]; d = cd; phase = 1
    for k in range(1, nv + 1):
        vid += 1; last = k == nv
        phase = R.choices([1, 2, 3, 4], weights=[22, 10, 18, 50])[0] if last else R.choice([4, 4, 5])
        if p[6] == 'Completed' and last and R.random() < .8: phase = 4
        chk = R.randint(1, N_USER) if phase >= 2 else None; apr = R.randint(1, N_USER) if phase >= 3 else None
        ad = after(d, 1, 30) if apr else None
        vers.append((vid, did, k, 0, chr(64 + k) if cat == 'Technical' else str(k), owner if R.random() < .7 else R.randint(1, N_USER), d, phase, chk, apr, ad, R.randint(20, 90000), R.choice([None, 'Customer comments updated', 'Dimensions corrected', 'Nozzle orientation changed', 'Material changed', 'Updated after site survey', 'Typing errors fixed', 'Issued for construction']) if k > 1 else 'First issue', last))
        if R.random() < .55:
            whid += 1; wh.append((whid, vid, phase, chk or owner, ad or d, None))
        if phase == 2 and last and R.random() < .8:
            asid += 1; assigns.append((asid, vid, 2, chk, after(d, 3, 30), None))
        if phase >= 3 and R.random() < .12:
            dlid += 1; cc = p[3]; deliv.append((dlid, vid, cc, R.choice(comp_contacts[cc]), ad or d, owner, R.choice(['Email', 'Email', 'Portal', 'Paper', 'USB'])))
        if not last: d = after(d, 5, 240)
    docs.append((did, '%s-%s-%05d' % (p[1][2:].replace('-', ''), DISC[disc - 1][0], did % 100000), title, ty, disc, p[0], pfold[(p[0], FOLD[cat])], R.choice(TYPEFMT[ty]), owner, cd, d, cl, phase, lang, ty in (20, 21, 22, 23), R.randint(1, N_USER) if phase == 1 and R.random() < .15 else None))
    if cat == 'Technical':
        if R.random() < .6: info.append((did, 4, tag))
        if ty in (1, 3, 4) and R.random() < .8: info.append((did, 1, R.choice(['1:1', '1:5', '1:10', '1:20', '1:50', '1:100']))); info.append((did, 2, R.choice(['A0', 'A1', 'A1', 'A2', 'A3', 'A3', 'A4'])))
        if ty in (5, 7) and R.random() < .6: info.append((did, 7, str(R.choice([6, 10, 16, 25, 40])))); info.append((did, 8, str(R.choice([60, 90, 120, 180, 250, 400]))))
        if R.random() < .25: info.append((did, 3, '%s-%05d' % (R.choice(['KD', 'CD', 'DOC', 'TR']), R.randint(1, 99999))))
        if R.random() < .45: itemdocs.append((R.randint(n_std + 1, N_ITEM), did, {2: 'Model', 5: 'Datasheet'}.get(ty, 'Drawing')))
    if ty == 11:
        info.append((did, 5, str(R.randint(5, 900) * 1000))); vu = after(cd, 200, 1500 + 400); info.append((did, 6, vu.isoformat()))
        if R.random() < .6: rmid += 1; remind.append((rmid, did, owner, vu - dt.timedelta(days=60), 'Renew or terminate the contract', vu < D1 and R.random() < .7))
    if ty == 15:
        emid += 1; emails.append((emid, did, R.choice(contacts)[3] if R.random() < .6 else users[owner - 1][3], users[R.randint(0, N_USER - 1)][3], R.choice(['RE: ', 'FW: ', '', '']) + '%s %s %s' % (eq, tag, R.choice(['comments', 'delivery time', 'question', 'approval', 'offer request', 'schedule'])), cd))
    if docs[-1][14] and R.random() < .5:
        for u in R.sample(range(1, N_USER + 1), R.randint(1, 6)): qreads.append((did, u, after(cd, 1, 90)))
        qdist.append((did, R.randint(1, 12)))
    for tg in R.sample(range(1, 31), R.choices([0, 1, 2, 3], weights=[45, 30, 18, 7])[0]): dtags.append((did, tg))
    for _ in range(R.choices([0, 2, 5, 9, 18], weights=[30, 30, 22, 13, 5])[0]):
        auid += 1; audit.append((auid, did, R.randint(1, N_USER), R.choices(['Open', 'Print', 'Modify', 'Download'], weights=[62, 10, 18, 10])[0], after(cd, 0, 900)))
    if R.random() < .45 and ty in (5, 8, 9, 10, 11, 12, 19, 21, 22, 23, 7, 16, 15):
        fi = lang == 'fi'; ph = R.sample(PHR_FI if fi else PHR_EN, R.randint(1, 4)); se = R.sample(SENT_FI if fi else SENT_EN, 3)
        contents.append((did, '%s. %s %s %s %s. %s %s' % (title, se[0], se[1], '. '.join(x.capitalize() for x in ph), 'Equipment tag %s' % tag, se[2], 'Project %s for %s.' % (p[1], next(x[1] for x in comps if x[0] == p[3])) if did % 3 == 0 else '')))
    if R.random() < .04 and did > 50: links.append((did, did - R.randint(1, 49), R.choice(['Reference', 'Attachment', 'Replaces'])))
    if did % 50000 == 0: log('docs', did, '%.0fs' % (time.time() - t0))
load('Documents', docs); load('DocumentVersions', vers); load('DocumentInfo', sorted(set(info), key=lambda r: (r[0], r[1])))
seenid = set(); itemdocs = [x for x in itemdocs if (x[0], x[1]) not in seenid and not seenid.add((x[0], x[1]))]
load('ItemDocuments', itemdocs); load('WorkflowHistory', wh); load('Assignments', assigns); load('Deliveries', deliv); load('Reminders', remind); load('Emails', emails)
load('QualityReads', sorted(set((a, b) for a, b, _ in qreads)) and list({(a, b): (a, b, cdt) for a, b, cdt in qreads}.values())); load('QualityDistribution', qdist)
load('DocumentTags', dtags); load('AuditLog', audit); load('DocumentLinks', sorted(set((a, b, t) for a, b, t in links), key=lambda r: (r[0], r[1])))
load('DocumentDenies', sorted({(R.randint(1, N_DOC), R.randint(1, N_USER)) for _ in range(int(3000 * SCALE) + 50)}))
load('DocumentContents', contents)
for st in S.INDEXES.split(';\n'):
    if st.strip(): cur.execute(st)
log('indexes done')
cur.execute("IF NOT EXISTS (SELECT 1 FROM sys.fulltext_catalogs WHERE name = 'DocVaultCat') CREATE FULLTEXT CATALOG DocVaultCat")
cur.execute("CREATE FULLTEXT INDEX ON dbo.DocumentContents(ContentText LANGUAGE 1033) KEY INDEX PK_DocumentContents ON DocVaultCat WITH CHANGE_TRACKING AUTO")
cur.execute("CREATE SCHEMA s"); cur.execute("CREATE SCHEMA leg")
for style in ('s', 'leg'):
    for v in S.view_sql(style): cur.execute(v)
    cur.execute(S.fn_sql(style))
cur.execute("IF SUSER_ID('kysy_reader') IS NULL CREATE LOGIN kysy_reader WITH PASSWORD = %s, CHECK_POLICY = OFF", (ro,))
cur.execute("CREATE USER kysy_reader FOR LOGIN kysy_reader"); cur.execute("GRANT SELECT ON SCHEMA::s TO kysy_reader"); cur.execute("GRANT SELECT ON SCHEMA::leg TO kysy_reader")
for _ in range(120):
    cur.execute("SELECT FULLTEXTCATALOGPROPERTY('DocVaultCat', 'PopulateStatus')")
    if cur.fetchone()[0] == 0: break
    time.sleep(5)
cur.execute("SELECT SUM(size) * 8 / 1024 FROM sys.database_files"); log('db size MB', cur.fetchone()[0])
for t in ('Documents', 'DocumentVersions', 'AuditLog', 'Items', 'Structures', 'DocumentContents', 'UserProject'):
    cur.execute('SELECT COUNT(*) FROM ' + t); log(t, cur.fetchone()[0])
log('GEN_DONE')
