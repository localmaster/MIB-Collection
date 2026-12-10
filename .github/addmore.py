"""Add MIB modules missing from MIB-Collection, sorted into vendor folders.

Usage: python -I addmore.py <repo_dir> <enterprise-numbers.txt> <report.json> <source>...
  source = <tar.gz>:<path-prefix>[:<forced-vendor>]   (priority = order given)
New module = module name (DEFINITIONS ::= BEGIN) not present anywhere in the collection.
Vendor = folder already holding most modules of the same IANA enterprise number,
else module-name prefix of an existing folder, else IANA organisation name; else 'unsorted'.
For a forced vendor, newer (LAST-UPDATED) versions replace files in that folder.
"""
import json, os, re, sys, tarfile
from collections import Counter, defaultdict

repo, pen_path, report_path, *sources = sys.argv[1:]
MOD_RE = re.compile(rb'^\s*([A-Za-z][A-Za-z0-9-]*)\s+DEFINITIONS\s*(?:[A-Z]+\s+TAGS\s*)?::=\s*BEGIN', re.M)
UPD_RE = re.compile(rb'LAST-UPDATED\s+"(\d{10,12})Z?"')
ASSIGN_RE = re.compile(rb'\b([a-z][A-Za-z0-9-]*)\s+(?:MODULE-IDENTITY|OBJECT-IDENTITY|OBJECT\s+IDENTIFIER|OBJECT-TYPE|NOTIFICATION-TYPE|OBJECT-GROUP|MODULE-COMPLIANCE)\b.*?::=\s*\{\s*([^}]*)\}', re.S)
COMMENT_RE = re.compile(rb'--[^\n]*?(--|$)', re.M)
SKIP_DIRS = {'.git', '.github'}


def strip(data):
    return COMMENT_RE.sub(b'', data)


def modinfo(data):
    mods = [m.decode() for m in MOD_RE.findall(data)]
    upd = [u.decode() for u in UPD_RE.findall(data)]
    full = lambda u: (('19' if int(u[:2]) > 70 else '20') + u) if len(u) == 10 else u
    return mods, max((full(u) for u in upd), default='')


parent = {}  # identifier -> list of tokens of its { ... } value


def index_assign(data):
    for name, val in ASSIGN_RE.findall(strip(data)):
        toks = re.findall(rb'[A-Za-z][A-Za-z0-9-]*(?:\(\d+\))?|\d+', val)
        parent.setdefault(name.decode(), [t.decode() for t in toks])


STD_ROOTS = {'iso', 'mib-2', 'internet', 'transmission', 'snmpModules', 'mgmt', 'experimental', 'mib', 'snmpV2', 'org', 'dod', 'ccitt', 'joint-iso-ccitt', 'directory', 'security', 'zeroDotZero', 'ieee802dot1mibs', 'ieee8021paeMIB'}


def enterprise_of(ident, depth=0):
    if depth > 40 or ident not in parent:
        return None
    toks = parent[ident]
    names = [re.sub(r'\(\d+\)', '', t) for t in toks]
    if 'enterprises' in names:
        i = names.index('enterprises')
        if i + 1 < len(toks):
            m = re.search(r'(\d+)\)?$', toks[i + 1])
            if m:
                return int(m.group(1))
        return None
    if toks and names[0] in STD_ROOTS:
        return 'std'
    if toks and re.fullmatch(r'\d+', toks[0]):
        return None
    return enterprise_of(names[0], depth + 1) if toks else None


def file_enterprise(data):
    std = None
    for name, _ in ASSIGN_RE.findall(strip(data))[:20]:
        e = enterprise_of(name.decode())
        if isinstance(e, int):
            return e
        if e == 'std':
            std = 'std'
    return std


def norm(x):
    return re.sub(r'[^a-z0-9]', '', x.lower())


# --- existing collection
existing = {}       # rel(lower) -> rel
mods_existing = {}  # module -> rel
folder_files = defaultdict(list)
for root, dirs, files in os.walk(repo):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        if f.startswith('.'):
            continue
        p = os.path.join(root, f)
        rel = os.path.relpath(p, repo).replace('\\', '/')
        data = open(p, 'rb').read()
        existing[rel.lower()] = rel
        index_assign(data)
        for m in modinfo(data)[0]:
            mods_existing.setdefault(m, rel)
        folder_files[rel.split('/')[0]].append(data)

# --- candidates
cands = []
for spec in sources:
    parts = spec.split(':')
    tar, prefix, forced = parts[0], parts[1], (parts[2] if len(parts) > 2 else None)
    with tarfile.open(tar) as t:
        for m in t:
            if not m.isfile() or m.size > 50_000_000:
                continue
            rel = m.name.split('/', 1)[1] if '/' in m.name else m.name
            if not any(rel.startswith(p) for p in prefix.split(',')):
                continue
            data = t.extractfile(m).read()
            if b'\0' in data[:4096]:
                continue
            mods, upd = modinfo(data)
            if not mods:
                continue
            index_assign(data)
            cands.append((spec, os.path.basename(rel), data, mods, upd, forced))

# enterprise -> folder (majority)
ent_folder = defaultdict(Counter)
for folder, datas in folder_files.items():
    if folder in ('rfc', 'net-snmp', 'common'):
        continue
    for d in datas:
        e = file_enterprise(d)
        if isinstance(e, int):
            ent_folder[e][folder] += 1
ent_folder = {e: c.most_common(1)[0][0] for e, c in ent_folder.items()
              if c.most_common(1)[0][1] >= 5 and c.most_common(1)[0][1] >= 0.6 * sum(c.values())}

pen = {}
cur = None
for line in open(pen_path, encoding='utf-8', errors='replace'):
    s = line.rstrip('\n')
    if re.fullmatch(r'\d+', s.strip()):
        cur = int(s.strip())
    elif cur is not None and s.startswith('  ') and not s.startswith('    ') and cur not in pen:
        pen[cur] = s.strip()


def slug(org):
    org = re.sub(r'\(.*?\)', '', org)
    org = re.sub(r'(?i)[,.]?\s*\b(inc|incorporated|corp|corporation|co|ltd|limited|llc|gmbh|ag|s\.?a|b\.?v|plc|oy|ab|as|srl|spa|pty|company|technologies|technology|communications|networks|systems)\b\.?', ' ', org)
    s = re.sub(r'[^a-z0-9]+', '-', org.lower()).strip('-')
    return '-'.join(s.split('-')[:3])[:40].strip('-') or None


PREFIX_ALIAS = {'bianca': 'bintec', 'dlinkprime': 'd-link', 'g3': 'avaya', 'at': 'allied', 'ctron': 'cabletron', 'a3com': '3com', 'wellfleet': 'nortel',
                's5': 'nortel', 'rapidcity': 'nortel', 'brcm': 'broadcom', 'ascend': 'ascend', 'h3c': 'h3c', 'hh3c': 'h3c'}


def by_org(e):
    org = norm(pen.get(e, ''))
    if not org:
        return None
    for f in folders:
        k = norm(f)
        if len(k) >= 3 and org.startswith(k):
            return f
    return None


folders = sorted((f for f in folder_files if f not in ('rfc', 'net-snmp', 'common')), key=len, reverse=True)


def by_prefix(mod):
    first = mod.split('-')[0].lower()
    if first in PREFIX_ALIAS:
        return PREFIX_ALIAS[first]
    tok = norm(first)
    for f in folders:
        if len(norm(f)) >= 3 and norm(f) == tok:
            return f
    return None


added, replaced, how = [], [], Counter()
taken = dict(existing)
seen_mods = set(mods_existing)
for spec, name, data, mods, upd, forced in cands:
    mod = mods[0]
    if mod in seen_mods:
        if forced:
            rel = mods_existing.get(mod)
            if rel and rel.split('/')[0] == forced:
                old = open(os.path.join(repo, rel), 'rb').read()
                if upd and upd > modinfo(old)[1]:
                    open(os.path.join(repo, rel), 'wb').write(data)
                    replaced.append({'path': rel, 'from': spec.split(':')[0], 'last_updated': upd})
        continue
    if forced:
        vendor, why = forced, 'forced'
    else:
        e = file_enterprise(data)
        ent = e if isinstance(e, int) else None
        if by_prefix(mod):
            vendor, why = by_prefix(mod), 'prefix'
        elif ent is not None and by_org(ent):
            vendor, why = by_org(ent), 'iana->folder'
        elif ent is not None and ent in ent_folder:
            vendor, why = ent_folder[ent], 'enterprise->folder'
        elif ent is not None and slug(pen.get(ent, '')):
            vendor, why = slug(pen[ent]), 'iana'
        elif e == 'std':
            vendor, why = 'common', 'standard'
        else:
            vendor, why = 'unsorted', 'unknown'
    fname = name
    rel = f'{vendor}/{fname}'
    if rel.lower() in taken:
        fname = mod + (os.path.splitext(name)[1] or '')
        rel = f'{vendor}/{fname}'
        if rel.lower() in taken:
            continue
    p = os.path.join(repo, vendor, fname)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'wb').write(data)
    taken[rel.lower()] = rel
    seen_mods.update(mods)
    added.append({'path': rel, 'module': mod, 'source': spec.split(':')[0].split('/')[-1], 'how': why})
    how[why] += 1

newf = Counter(a['path'].split('/')[0] for a in added if a['path'].split('/')[0] not in folder_files)
rep = {'added': len(added), 'replaced': len(replaced), 'how': how,
       'by_source': Counter(a['source'] for a in added), 'new_folders': len(newf),
       'new_folder_counts': dict(newf.most_common()), 'items': added, 'replaced_items': replaced}
json.dump(rep, open(report_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: rep[k] for k in ('added', 'replaced', 'how', 'by_source', 'new_folders')}, indent=1))
print(list(newf.most_common(40)))
