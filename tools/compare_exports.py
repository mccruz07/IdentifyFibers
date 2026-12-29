"""Compare a local demo export to the RC9 Linux reference, by numeric value.

python3 tools/compare_exports.py /path/to/IdentifyFibers-check.XXXXXX
python3 tools/compare_exports.py --case 2D_demo /folder/containing/both/CSVs
No third-party imports. Compares object IDs, not biological correspondence.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import struct
import sys

REF = Path(__file__).resolve().parents[1] / 'demo' / 'linux_exports.json'
DEFAULT = ('2D_demo', '2D_ridge', '3D_continuity')


def read_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('Missing or repeated column in ' + path.name)
        rows = list(reader)
    if any(None in r or None in r.values() for r in rows):
        raise ValueError('Malformed row in ' + path.name)
    return rows


def key(row):
    numbers = float(row['ImageNumber']), float(row['ObjectNumber'])
    if not all(i.is_integer() and i > 0 for i in numbers):
        raise ValueError('Unexpected object identifier')
    return tuple(map(int, numbers))


def rank(x):
    bits, = struct.unpack('>Q', struct.pack('>d', abs(x)))
    return -bits if x < 0 else bits


def compare(folder, ref):
    images = read_rows(folder / 'Image.csv')
    if len(images) != 1 or float(images[0]['ImageNumber']) != 1:
        raise ValueError('Expected exactly one image numbered 1')
    image = {k: v for k, v in images[0].items()
             if k.startswith(('Fiber', 'Count_Fibers', 'ModuleError_'))}
    if any(float(v) != 0 for k, v in image.items() if k.startswith('ModuleError_')):
        raise ValueError('A module reported an error')
    actual = read_rows(folder / 'Fibers.csv')
    rows = {key(r): r for r in actual}
    reference = [dict(zip(ref['columns'], r)) for r in ref['rows']]
    if (len(rows) != len(actual) or set(rows) != {key(r) for r in reference}
            or float(image['Count_Fibers']) != len(rows)):
        raise ValueError('Object identifiers or counts differ')
    checks = [('Image', ref['image'], image)]
    checks.extend(('Object %d' % key(r)[1], r, rows[key(r)]) for r in reference)
    total = changed = 0
    biggest = {}
    for item, expected, found in checks:
        if expected.keys() != found.keys():
            raise ValueError('Column mismatch: ' + str(sorted(expected.keys() ^ found.keys())))
        for col in expected:
            x, y = float(expected[col]), float(found[col])
            total += 1
            if x == y or (math.isnan(x) and math.isnan(y)):
                continue
            changed += 1
            delta = abs(x-y) if all(map(math.isfinite,(x,y))) else math.inf
            if col not in biggest or delta > biggest[col][0]:
                ulps = abs(rank(x)-rank(y)) if math.isfinite(delta) else 'n/a'
                biggest[col] = (delta, item, x, y, ulps)
    print('  %d objects, %d differing numeric entries out of %d' % (len(rows), changed, total))
    for col, (delta, item, x, y, ulps) in sorted(biggest.items()):
        print('  %s, %s: Linux %r, local %r, max absolute difference %.9g, ULP %s'
              % (item, col, x, y, delta, ulps))
    return 2 if changed else 0


def main():
    refs = json.loads(REF.read_text(encoding='utf-8'))
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder', type=Path)
    ap.add_argument('--case', choices=sorted(refs))
    args = ap.parse_args()
    status = 0
    for name in ([args.case] if args.case else DEFAULT):
        print(name)
        try:
            code = compare(args.folder if args.case else args.folder/name/'output', refs[name])
            if not status:
                status = code
        except (KeyError, OSError, ValueError, csv.Error) as e:
            print('  Cannot compare:', e, file=sys.stderr)
            status = 1
    return status


if __name__ == '__main__':
    sys.exit(main())
