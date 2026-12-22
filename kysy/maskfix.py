"""Masking v2 (after the freeze): a masked company name also swallows the rest of the name up to its legal form,
so 'X Bioproducts Sp. z o.o.' no longer leaves 'Bioproducts Sp. z' behind. Everything else is ladder.mask unchanged."""
import re
import ladder as L
TAIL = re.compile(r"(?:\s+[\w\-&]+){0,3}?\s+(?:oy\s+ab|oyj|oy|ab|gmbh|ag|as|sp\.\s*z\s*o\.\s*o\.?|sp\.\s*z\.?|o\u00fc|b\.\s*v\.?|ltd|inc)(?![\w])\.?(?:\s+\d{1,2}(?!\d))?", re.I)
def mask2(question, links):
    spans = [(a, b, v, '%s.%s' % (t, c)) for a, b, t, c, v, how in links if (t, c) in L.SENSITIVE]
    for p in L.PAT:
        for m in re.finditer(p, question): spans.append((m.start(), m.end(), m.group(0).strip('"\''), 'literal'))
    for m in re.finditer(r"(?<![\.\?!]\s)(?<!^)\b[A-Z\u00c5\u00c4\u00d6][\w\-]+(?:\s+[A-Z\u00c5\u00c4\u00d6][\w\-]+)*", question):
        if not any(a <= m.start() < b for a, b, _, _ in spans) and L.fold(m.group(0)) not in L.STOP: spans.append((m.start(), m.end(), m.group(0), 'unknown name'))
    ext = []
    for a, b, v, kind in spans:
        if kind != 'literal' and not kind.startswith(('Projects.', 'Items.', 'Documents.', 'Users.')):
            m = TAIL.match(question, b)
            if m: b = m.end(); v = v if kind != 'unknown name' else question[a:b]
        ext.append((a, b, v, kind))
    spans = sorted(ext, key=lambda s: (s[0], -(s[1] - s[0])))
    out, pos, table, n, byspan = [], 0, {}, 0, {}
    for a, b, v, kind in spans:
        if a < pos:
            if (a, b) in byspan: table[byspan[(a, b)]]['kinds'].append(kind)
            continue
        n += 1; ph = '[[V%d]]' % n; byspan[(a, b)] = ph
        table[ph] = dict(value=v, kinds=[kind], text=question[a:b]); out.append(question[pos:a] + ph); pos = b
    out.append(question[pos:])
    return ''.join(out), table
