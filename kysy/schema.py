"""Schema of the demo document-management database: base tables (dbo), per-user views in two naming styles (s = clean, leg = legacy)."""
TABLES = '''
CREATE TABLE Companies (CompanyID int PRIMARY KEY, Name nvarchar(120) NOT NULL, BusinessId varchar(12), Country nvarchar(40), City nvarchar(60), Industry nvarchar(60), CompanyType varchar(20), IsActive bit);
CREATE TABLE Contacts (ContactID int PRIMARY KEY, CompanyID int NOT NULL, FullName nvarchar(80), Email varchar(120), Phone varchar(30), JobTitle nvarchar(60));
CREATE TABLE Departments (DepartmentID int PRIMARY KEY, Name nvarchar(60));
CREATE TABLE Users (UserID int PRIMARY KEY, UserName varchar(40), FullName nvarchar(80), Email varchar(120), DepartmentID int, JobTitle nvarchar(60), ClearanceLevel tinyint, IsActive bit, UiLanguage char(2));
CREATE TABLE Groups (GroupID int PRIMARY KEY, Name nvarchar(60));
CREATE TABLE GroupMembers (GroupID int NOT NULL, UserID int NOT NULL, PRIMARY KEY (GroupID, UserID));
CREATE TABLE SecurityClasses (ClassLevel tinyint PRIMARY KEY, Code varchar(4), Name nvarchar(30));
CREATE TABLE Plants (PlantID int PRIMARY KEY, CompanyID int NOT NULL, Name nvarchar(80), City nvarchar(60), Country nvarchar(40));
CREATE TABLE Projects (ProjectID int PRIMARY KEY, ProjectCode varchar(20), Name nvarchar(120), CompanyID int, PlantID int, ManagerID int, Status varchar(20), StartDate date, EndDate date, BudgetEUR decimal(12,2));
CREATE TABLE ProjectMembers (ProjectID int NOT NULL, UserID int NOT NULL, Role nvarchar(40), PRIMARY KEY (ProjectID, UserID));
CREATE TABLE ProjectRights (ProjectID int NOT NULL, GroupID int NOT NULL, CanRead bit, CanPrint bit, CanModify bit, CanDelete bit, PRIMARY KEY (ProjectID, GroupID));
CREATE TABLE UserProject (UserID int NOT NULL, ProjectID int NOT NULL, PRIMARY KEY (UserID, ProjectID));
CREATE TABLE Folders (FolderID int PRIMARY KEY, ParentFolderID int, Name nvarchar(80), ProjectID int);
CREATE TABLE DocumentTypes (DocTypeID int PRIMARY KEY, Name nvarchar(50), Category nvarchar(30));
CREATE TABLE FileFormats (FormatID int PRIMARY KEY, Extension varchar(10), Description nvarchar(60), Application nvarchar(40));
CREATE TABLE Disciplines (DisciplineID int PRIMARY KEY, Name nvarchar(40));
CREATE TABLE WorkflowPhases (PhaseID int PRIMARY KEY, Name nvarchar(30), SortOrder int);
CREATE TABLE Documents (DocumentID int PRIMARY KEY, DocumentNumber varchar(30), Title nvarchar(200), DocTypeID int, DisciplineID int, ProjectID int, FolderID int, FormatID int, OwnerID int, CreatedDate date, ModifiedDate date, ClassLevel tinyint, PhaseID int, DocLanguage char(2), IsQualityDocument bit, CheckedOutBy int);
CREATE TABLE DocumentVersions (VersionID int PRIMARY KEY, DocumentID int NOT NULL, VersionNo int, SubVersionNo int, VersionLabel varchar(10), CreatedBy int, CreatedDate date, PhaseID int, CheckedBy int, ApprovedBy int, ApprovedDate date, FileSizeKB int, ChangeNote nvarchar(200), IsLatest bit);
CREATE TABLE InfoFields (FieldID int PRIMARY KEY, Name nvarchar(50), DataType varchar(10));
CREATE TABLE DocumentInfo (DocumentID int NOT NULL, FieldID int NOT NULL, FieldValue nvarchar(120), PRIMARY KEY (DocumentID, FieldID));
CREATE TABLE DocumentDenies (DocumentID int NOT NULL, UserID int NOT NULL, PRIMARY KEY (DocumentID, UserID));
CREATE TABLE WorkflowHistory (EventID int PRIMARY KEY, VersionID int, PhaseID int, UserID int, EventDate date, Comment nvarchar(200));
CREATE TABLE Assignments (AssignmentID int PRIMARY KEY, VersionID int, PhaseID int, AssignedTo int, DueDate date, DoneDate date);
CREATE TABLE Reminders (ReminderID int PRIMARY KEY, DocumentID int, UserID int, RemindDate date, Note nvarchar(200), IsDone bit);
CREATE TABLE Deliveries (DeliveryID int PRIMARY KEY, VersionID int, CompanyID int, ContactID int, DeliveredDate date, DeliveredBy int, Method varchar(20));
CREATE TABLE Items (ItemID int PRIMARY KEY, ItemCode varchar(30), Name nvarchar(120), Category nvarchar(40), Material nvarchar(40), Standard varchar(30), IsStandardPart bit, Unit varchar(8), WeightKg decimal(10,2), SupplierID int, Status varchar(20));
CREATE TABLE ItemDocuments (ItemID int NOT NULL, DocumentID int NOT NULL, Relation varchar(20), PRIMARY KEY (ItemID, DocumentID));
CREATE TABLE Structures (StructureID int PRIMARY KEY, ParentItemID int NOT NULL, ChildItemID int NOT NULL, Quantity decimal(10,2), Position int);
CREATE TABLE StructureFreezes (FreezeID int PRIMARY KEY, ItemID int, Label varchar(20), FrozenDate date, FrozenBy int);
CREATE TABLE DocumentLinks (FromDocumentID int NOT NULL, ToDocumentID int NOT NULL, LinkType varchar(20), PRIMARY KEY (FromDocumentID, ToDocumentID));
CREATE TABLE Emails (EmailID int PRIMARY KEY, DocumentID int, Sender varchar(120), Recipients varchar(300), Subject nvarchar(200), SentDate date);
CREATE TABLE QualityDistribution (DocumentID int NOT NULL, GroupID int NOT NULL, PRIMARY KEY (DocumentID, GroupID));
CREATE TABLE QualityReads (DocumentID int NOT NULL, UserID int NOT NULL, ReadDate date, PRIMARY KEY (DocumentID, UserID));
CREATE TABLE AuditLog (EventID int PRIMARY KEY, DocumentID int, UserID int, Action varchar(12), EventDate date);
CREATE TABLE Tags (TagID int PRIMARY KEY, Name nvarchar(40));
CREATE TABLE DocumentTags (DocumentID int NOT NULL, TagID int NOT NULL, PRIMARY KEY (DocumentID, TagID));
CREATE TABLE ErpItems (ItemID int PRIMARY KEY, ErpCode varchar(20), LastExport date);
CREATE TABLE DocumentContents (DocumentID int NOT NULL CONSTRAINT PK_DocumentContents PRIMARY KEY, ContentText nvarchar(max))
'''
INDEXES = '''
CREATE INDEX IX_Doc_Project ON Documents(ProjectID) INCLUDE (ClassLevel, DocTypeID, PhaseID);
CREATE INDEX IX_Doc_Number ON Documents(DocumentNumber);
CREATE INDEX IX_Doc_Owner ON Documents(OwnerID);
CREATE INDEX IX_Ver_Doc ON DocumentVersions(DocumentID) INCLUDE (IsLatest, PhaseID, ApprovedBy);
CREATE INDEX IX_Audit_Doc ON AuditLog(DocumentID);
CREATE INDEX IX_Audit_User ON AuditLog(UserID, EventDate);
CREATE INDEX IX_Struct_Parent ON Structures(ParentItemID);
CREATE INDEX IX_Struct_Child ON Structures(ChildItemID);
CREATE INDEX IX_ItemDoc_Doc ON ItemDocuments(DocumentID);
CREATE INDEX IX_Deliv_Ver ON Deliveries(VersionID);
CREATE INDEX IX_WH_Ver ON WorkflowHistory(VersionID);
CREATE INDEX IX_Info_Field ON DocumentInfo(FieldID, FieldValue);
CREATE INDEX IX_Items_Code ON Items(ItemCode);
CREATE INDEX IX_Proj_Company ON Projects(CompanyID)
'''
UID = "CAST(SESSION_CONTEXT(N'uid') AS int)"
DOCVIS = f"(d.ClassLevel <= (SELECT u.ClearanceLevel FROM dbo.Users u WHERE u.UserID = {UID}) AND EXISTS (SELECT 1 FROM dbo.UserProject up WHERE up.UserID = {UID} AND up.ProjectID = d.ProjectID) AND NOT EXISTS (SELECT 1 FROM dbo.DocumentDenies dd WHERE dd.DocumentID = d.DocumentID AND dd.UserID = {UID}))"
VISDOC = f"EXISTS (SELECT 1 FROM dbo.Documents d WHERE d.DocumentID = x.DocumentID AND {DOCVIS})"
VISVER = f"EXISTS (SELECT 1 FROM dbo.DocumentVersions v JOIN dbo.Documents d ON d.DocumentID = v.DocumentID WHERE v.VersionID = x.VersionID AND {DOCVIS})"
VISPROJ = f"EXISTS (SELECT 1 FROM dbo.UserProject up WHERE up.UserID = {UID} AND up.ProjectID = x.ProjectID)"
# view name -> (base table, row filter or None, note for the model)
VIEWS = [
 ('Companies', None, 'customers, suppliers and subcontractors; CompanyType is Customer, Supplier or Subcontractor'),
 ('Contacts', None, 'contact persons at companies'),
 ('Departments', None, None),
 ('Users', None, 'people who use the system; approvers, checkers, owners and managers are users'),
 ('Plants', None, 'customer sites; a project belongs to one plant'),
 ('Projects', VISPROJ, 'Status is Active, Completed, On hold or Cancelled'),
 ('ProjectMembers', VISPROJ, None),
 ('DocumentTypes', None, 'e.g. Drawing, 3D model, Datasheet, Report, Contract, Email; Category groups them'),
 ('FileFormats', None, 'file extension without dot, e.g. dwg, pdf, xlsx'),
 ('Disciplines', None, None),
 ('WorkflowPhases', None, 'In progress, Inspection, Accepted, Finished, Obsolete'),
 ('SecurityClasses', None, 'ClassLevel 0 public to 4 top secret'),
 ('Documents', __import__('re').sub(r'\bd\.', 'x.', DOCVIS), 'one row per document; PhaseID is the phase of its latest version'),
 ('DocumentVersions', VISVER.replace('x.VersionID', 'x.VersionID'), 'IsLatest = 1 marks the latest version of a document; ApprovedBy and CheckedBy are UserIDs'),
 ('InfoFields', None, 'names of the extra info-card fields'),
 ('DocumentInfo', VISDOC, 'info-card values as text, one row per document and field, e.g. sheet size, drawing scale, equipment tag, valid-until date; join InfoFields for the field name'),
 ('Deliveries', VISVER, 'which version was delivered to which company and contact; when listing what was delivered or sent, give DocumentNumber and VersionLabel'),
 ('WorkflowHistory', VISVER, 'phase changes of versions'),
 ('Reminders', VISDOC, 'date reminders on documents, e.g. contract renewal'),
 ('Items', None, 'components and assemblies; IsStandardPart = 1 for library parts; ItemCode A-... is an assembly, N-... a part, STD-... a standard part'),
 ('ItemDocuments', VISDOC, 'links items to their drawings, models and datasheets'),
 ('Structures', None, 'product structure: the parts list (BOM) of an assembly item. ParentItemID contains ChildItemID, Quantity pieces. Questions about the parts list or contents of an item code use this view, not documents. Where an item is used means: the assemblies (parents) that contain it'),
 ('DocumentLinks', VISDOC.replace('x.DocumentID', 'x.FromDocumentID'), 'references and attachments between documents'),
 ('Emails', VISDOC, 'archived emails; each is also a document'),
 ('QualityReads', VISDOC, 'who has read which quality document'),
 ('AuditLog', VISDOC, 'Action is Open, Print, Modify or Download'),
 ('Tags', None, None),
 ('DocumentTags', VISDOC, None),
]
LEG_T = dict(Companies='YRITYS', Contacts='YHTHLO', Departments='OSASTO', Users='KAYTTAJA', Plants='LAITOS', Projects='PROJ', ProjectMembers='PROJ_JASEN', DocumentTypes='DOK_TYYPPI', FileFormats='TIED_MUOTO', Disciplines='TEKNALA', WorkflowPhases='TYOVAIHE', SecurityClasses='TURVALK', Documents='DOK', DocumentVersions='DOK_VERS', InfoFields='KORTTI_KENTTA', DocumentInfo='DOK_KORTTI', Deliveries='TOIMITUS', WorkflowHistory='TYOKULKU_HIST', Reminders='MUISTUTUS', Items='NIMIKE', ItemDocuments='NIMIKE_DOK', Structures='RAKENNE', DocumentLinks='DOK_LINKKI', Emails='SPOSTI', QualityReads='LAATU_LUETTU', AuditLog='LOKI', Tags='AVAINSANA', DocumentTags='DOK_AVAINS')
LEG_W = dict(Company='YRI', Contact='YHT', Department='OS', User='KAYT', Plant='LAIT', Project='PROJ', Document='DOK', Doc='DOK', Version='VERS', Item='NIM', Field='KENTTA', Tag='AVS', Phase='VAIHE', Format='MUOTO', Discipline='TALA', Type='TYYP', ID='ID', Name='NIMI', Full='KOKO', Code='KOODI', Number='NRO', No='NRO', Title='OTSIKKO', Country='MAA', City='KAUP', Industry='TOIMIALA', Is='ON', Active='AKT', Email='SPOSTI', Phone='PUH', Job='TEHT', Clearance='TURVA', Level='TASO', Class='LK', Ui='KL', Language='KIELI', Status='TILA', Start='ALKU', End='LOPPU', Date='PVM', Budget='BUDJ', EUR='EUR', Manager='PAALL', Role='ROOLI', Category='RYHMA', Extension='PAATE', Description='KUVAUS', Application='SOVELLUS', Sort='JARJ', Order='NRO', Folder='KANSIO', Owner='OMIST', Created='LUOTU', Modified='MUOK', Quality='LAATU', Checked='TARK', Out='ULOS', By='KAYT', Sub='ALA', Label='TUNNUS', Approved='HYV', File='TIED', Size='KOKO', KB='KT', Change='MUUTOS', Note='HUOM', Latest='VIIM', Data='TIETO', Value='ARVO', Delivery='TOIM', Delivered='TOIM', Method='TAPA', Event='TAP', Comment='KOMM', Reminder='MUIST', Remind='MUIST', Done='TEHTY', Material='MATER', Standard='STD', Part='OSA', Unit='YKS', Weight='PAINO', Kg='KG', Supplier='TOIMITT', Relation='SUHDE', Structure='RAK', Parent='YLA', Child='ALI', Quantity='KPL', Position='POS', From='MISTA', To='MIHIN', Link='LINKKI', Sender='LAHETT', Recipients='VASTOT', Subject='AIHE', Sent='LAH', Read='LUETTU', Action='TOIMINTO', Content='SISALTO', Text='TEKSTI', Business='YTUNNUS', Id='', Member='JASEN')
import re
def leg_col(c):
    parts = re.findall(r'[A-Z]+(?![a-z])|[A-Z][a-z]+', c)
    out = [LEG_W.get(p, p.upper()) for p in parts]
    return '_'.join(o for o in out if o)
def table_cols(name):
    m = re.search(r'CREATE TABLE %s \((.*?)\);?\n' % name, TABLES + '\n', re.S)
    body = m.group(1)
    cols, depth, cur = [], 0, ''
    for ch in body:
        if ch == '(': depth += 1
        if ch == ')': depth -= 1
        if ch == ',' and depth == 0: cols.append(cur.strip()); cur = ''
        else: cur += ch
    cols.append(cur.strip())
    res = []
    for c in cols:
        if c.upper().startswith('PRIMARY KEY'): continue
        nm, rest = c.split(' ', 1)
        typ = re.sub(r'\s*(NOT NULL|PRIMARY KEY|CONSTRAINT \w+).*', '', rest).strip()
        res.append((nm, typ))
    return res
def view_sql(style):
    out = []
    for name, filt, note in VIEWS:
        cols = table_cols(name)
        if style == 's':
            sel = ', '.join('x.' + c for c, _ in cols); vn = 's.' + name
        else:
            sel = ', '.join('x.%s AS %s' % (c, leg_col(c)) for c, _ in cols); vn = 'leg.' + LEG_T[name]
        out.append('CREATE VIEW %s AS SELECT %s FROM dbo.%s x%s' % (vn, sel, name, (' WHERE ' + filt) if filt else ''))
    return out
FT = {'s': 's.SearchText', 'leg': 'leg.HAE_TEKSTI'}
def fn_sql(style):
    col = 'DocumentID' if style == 's' else 'DOK_ID'
    return ("CREATE FUNCTION %s (@query nvarchar(400)) RETURNS TABLE AS RETURN (SELECT x.[KEY] AS %s, x.[RANK] AS %s FROM CONTAINSTABLE(dbo.DocumentContents, ContentText, @query) x WHERE %s)"
            % (FT[style], col, 'Rank' if style == 's' else 'OSUMA', VISDOC.replace('x.DocumentID', 'x.[KEY]')))
def ft_note(style):
    col = 'DocumentID' if style == 's' else 'DOK_ID'
    return ("%s(query) is a table function for searching the text inside files. It returns %s for every document whose text matches a full-text query. "
            "Use it like: JOIN %s('\"pressure test\" OR painekoe') ft ON ft.%s = d.%s. Put phrases of several words in double quotes inside the query string; combine terms with AND, OR, AND NOT. There is no table with the text itself."
            % (FT[style], col, FT[style], col, col))
def prompt_schema(style, notes=True):
    lines = []
    for name, filt, note in VIEWS:
        cols = table_cols(name)
        if style == 's': t = 's.' + name; cs = ', '.join('%s %s' % (c, ty) for c, ty in cols)
        else: t = 'leg.' + LEG_T[name]; cs = ', '.join('%s %s' % (leg_col(c), ty) for c, ty in cols)
        lines.append('%s (%s)%s' % (t, cs, ('  -- ' + note) if (note and notes) else ''))
    return '\n'.join(lines) + '\n' + ft_note(style)
if __name__ == '__main__':
    print(prompt_schema('s')); print(); print(prompt_schema('leg', False)); print(len(prompt_schema('s')))
