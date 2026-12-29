"""Prepare a per-object inspection list from a CellProfiler object CSV.

Usage: python tools/review_objects.py Fibers.csv review.csv
No original columns or objects are changed. No external dependencies.
"""
import argparse
import csv
import math
from pathlib import Path


def review(src, dst):
    with Path(src).open(encoding='utf-8-sig', newline='') as handle:
        rows = csv.DictReader(handle)
        cols = rows.fieldnames or []
        modes = [('Fiber_', 'CenterlineLength', 'px'),
                 ('Fiber3D_', 'PathLength_um', 'um')]
        found = [(prefix, length, unit) for prefix, length, unit in modes
                 if (prefix + 'ComponentPathCount') in cols]
        if len(found) != 1:
            raise ValueError('Select a 2D or 3D object export with ComponentPathCount.')
        prefix, length, unit = found[0]
        need = {'ImageNumber', 'ObjectNumber', prefix + 'TouchesAnalysisEdge', prefix + length}
        if need.difference(cols):
            raise ValueError('Missing columns: ' + ', '.join(sorted(need.difference(cols))))
        seen, results = set(), []
        monitored = need | {prefix + 'ComponentPathCount'}
        monitored |= set(cols).intersection({
            'Fiber_ContactRefined', 'Fiber_SharedCenterlineFraction', 'Fiber_RidgePairWarning',
            'Fiber3D_RejoiningPathCount', 'Fiber_FlankSupportFraction'})
        for row in rows:
            if None in row or any(not (row.get(k) or '').strip() for k in monitored):
                raise ValueError(f'Missing or malformed measurement on CSV line {rows.line_num}')
            key = (int(row['ImageNumber']), int(row['ObjectNumber']))
            if key in seen:
                raise ValueError('Duplicate image and object ID. Use one analysis per file.')
            seen.add(key)
            group = float(row[prefix + 'ComponentPathCount'])
            edge = float(row[prefix + 'TouchesAnalysisEdge'])
            size = float(row[prefix + length])
            if not group.is_integer() or group < 1 or edge not in (0, 1) or not math.isfinite(size) or size < 0:
                raise ValueError('Invalid measurement for image and object ' + str(key))
            pair = float(row.get("Fiber_RidgePairWarning", 0))
            if pair not in (0, 1):
                raise ValueError('Invalid ridge pair warning for ' + str(key))
            rejoin = float(row.get('Fiber3D_RejoiningPathCount', 0))
            if not rejoin.is_integer() or not 0 <= rejoin < group:
                raise ValueError('Invalid count of rejoining partners for ' + str(key))
            support = float(row.get('Fiber_FlankSupportFraction', 1))
            if not 0 < support <= 1:
                raise ValueError('Invalid flank support fraction for ' + str(key))
            flags = []
            revised = float(row.get('Fiber_ContactRefined', 0))
            shared = float(row.get('Fiber_SharedCenterlineFraction', 0))
            if revised not in (0, 1) or not 0 <= shared <= 1:
                raise ValueError('Invalid contact measurement for ' + str(key))
            if revised:
                flags.append('inspect refitted contact')
            if shared:
                flags.append(f'inspect shared centerline (fraction {shared:.6g})')
            if rejoin:
                flags.append(f'inspect rejoining paths (partners {int(rejoin)})')
            if support < 1:
                flags.append(f'inspect side profiles (fraction sampled {support:.6g})')
            if pair:
                flags.append('inspect parallel ridges')
            if group > 1:
                flags.append('inspect junction')
            if edge:
                flags.append('inspect boundary')
            results.append((*key, int(group), int(edge), size, unit, ' + '.join(flags) or 'no flag'))
    # File is created only after validating every record. Never overwrite data.
    with Path(dst).open('x', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(['ImageNumber', 'ObjectNumber', 'ComponentPathCount',
                         'TouchesAnalysisEdge', 'PathLength', 'Unit', 'Review'])
        writer.writerows(sorted(results, key=lambda row: (row[0], row[-1] == 'no flag', row[1])))
    return len(results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        n = review(args.input, args.output)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(f'{n} objects listed. A flag indicates where to look. It is not an error score.')
