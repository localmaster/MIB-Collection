"""Merge Netdisco + LibreNMS MIB collections into one vendor-organised tree.

Usage: python -I merge.py <netdisco.tar.gz> <librenms.tar.gz> <out_dir> <report.json>
Reads tarballs directly (no extraction -> no case-insensitive FS clobbering).
"""
import hashlib, json, os, re, sys, tarfile
from collections import defaultdict

nd_tar, lb_tar, out, report_path = sys.argv[1:5]

ND_SKIP_TOP = {'EXTRAS', '.github'}
ALIASES = {  # LibreNMS OS-folder (normalised) -> vendor folder
    'comware': 'h3c', 'arubaos': 'aruba', 'arubaoscx': 'aruba', 'awplus': 'allied',
    'screenos': 'netscreen', 'paloaltonetworks': 'paloalto', 'dlinkdgs1250': 'd-link',
    'eltexmes21xx': 'eltex', 'eltexmes23xx': 'eltex', 'eltexmes24xx': 'eltex',
    'xirrusaos': 'xirrus', 'hpmsm': 'colubris', 'apccpdu': 'apc',
}
MOD_RE = re.compile(rb'^\s*([A-Za-z][A-Za-z0-9-]*)\s+DEFINITIONS\s*(?:[A-Z]+\s+TAGS\s*)?::=\s*BEGIN', re.M)
UPD_RE = re.compile(rb'LAST-UPDATED\s+"(\d{10,12})Z?"')


def norm(name):
    return re.sub(r'[^a-z0-9]', '', name.lower())


def modinfo(data):
    mods = [m.decode() for m in MOD_RE.findall(data)]
    upd = [u.decode() for u in UPD_RE.findall(data)]
    # 10-digit = YYMMDDHHMM (19xx/20xx), 12-digit = YYYYMMDDHHMM
    def full(u):
        if len(u) == 10:
            return ('19' if int(u[:2]) > 70 else '20') + u
        return u
    return mods, max((full(u) for u in upd), default='')


def read(tarpath, prefix_strip, want):
    items = []
    with tarfile.open(tarpath) as t:
        for m in t:
            if not m.isfile():
                continue
            parts = m.name.split('/')[1:]  # strip archive root
            rel = want(parts)
            if rel is None:
                continue
            data = t.extractfile(m).read()
            items.append((rel, data))
    return items


def nd_want(parts):
    if len(parts) < 2 or parts[0] in ND_SKIP_TOP:
        return None
    return parts


def lb_want(parts):
    if len(parts) < 2 or parts[0] != 'mibs':
        return None
    p = parts[1:]
    if len(p) == 1:
        return ['common', p[0]]
    return p


nd = read(nd_tar, 1, nd_want)
lb = read(lb_tar, 1, lb_want)

# vendor folder canonical names: netdisco names win, librenms mapped by normalised name
canon = {}
for parts, _ in nd:
    canon.setdefault(norm(parts[0]), parts[0])

out_files = {}          # lower-case relpath -> (relpath, data, source)
by_vendor_mod = {}      # (vendor_norm, module) -> lower relpath
by_hash = defaultdict(set)
stats = defaultdict(int)
replaced, collisions, skipped_dup = [], [], []


def add(relparts, data, src):
    vendor = relparts[0]
    rel = '/'.join(relparts)
    key = rel.lower()
    if key in out_files:
        collisions.append({'path': rel, 'source': src, 'kept': out_files[key][2]})
        return
    out_files[key] = (rel, data, src)
    by_hash[hashlib.sha1(data).hexdigest()].add(norm(vendor))
    for mod in modinfo(data)[0]:
        by_vendor_mod.setdefault((norm(vendor), mod), key)
    stats[src] += 1


for parts, data in nd:
    add(parts, data, 'netdisco')

for parts, data in lb:
    vn = norm(parts[0])
    alias = ALIASES.get(vn)
    if alias:
        vn = norm(alias)
    if parts[0] == 'common':
        # общие MIB LibreNMS: дубль, если такой же файл уже есть в rfc/net-snmp Netdisco
        vn_check = {'rfc', 'netsnmp', 'common'}
    else:
        vn_check = {vn}
    vendor = canon.get(vn, alias or (parts[0].lower() if parts[0] != 'common' else 'common'))
    h = hashlib.sha1(data).hexdigest()
    rel = '/'.join([vendor] + parts[1:])
    if by_hash.get(h, set()) & (vn_check | {vn}):
        skipped_dup.append({'path': rel, 'reason': 'identical'}); stats['dup_identical'] += 1
        continue
    mods, upd = modinfo(data)
    existing = None
    for mod in mods:
        for v in vn_check:
            k = by_vendor_mod.get((v, mod))
            if k:
                existing = k; break
        if existing:
            break
    if existing:
        e_rel, e_data, e_src = out_files[existing]
        if e_src == 'netdisco' and upd and upd > modinfo(e_data)[1]:
            out_files[existing] = (e_rel, data, 'librenms-newer')
            replaced.append({'path': e_rel, 'librenms': rel, 'last_updated': upd})
            stats['replaced_newer'] += 1
        else:
            skipped_dup.append({'path': rel, 'reason': 'same module', 'kept': e_rel})
            stats['dup_module'] += 1
        continue
    add([vendor] + parts[1:], data, 'librenms')

os.makedirs(out, exist_ok=True)
vendors = defaultdict(int)
size = 0
for rel, data, src in out_files.values():
    p = os.path.join(out, *rel.split('/'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as f:
        f.write(data)
    vendors[rel.split('/')[0]] += 1
    size += len(data)

report = {
    'stats': dict(stats), 'files': len(out_files), 'bytes': size, 'vendors': len(vendors),
    'vendor_counts': dict(sorted(vendors.items())), 'replaced': replaced,
    'collisions': collisions, 'skipped': skipped_dup,
    'big': sorted([(r, len(d)) for r, d, _ in out_files.values() if len(d) > 50_000_000]),
}
with open(report_path, 'w', encoding='utf-8') as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
print(json.dumps({k: report[k] for k in ('stats', 'files', 'bytes', 'vendors', 'big')}, indent=1))
print('collisions', len(collisions), 'replaced', len(replaced))
