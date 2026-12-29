"""Shell launch and reference checks. No installed macOS app required."""
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import pytest

ROOT = Path(__file__).resolve().parents[1]
REFS = json.loads((ROOT / "demo/linux_exports.json").read_text())


def tables(dest, name):
    dest.mkdir(parents=True, exist_ok=True)
    data = REFS[name]
    with (dest / 'Fibers.csv').open('w', newline='') as f:
        csv.writer(f).writerows([data['columns']] + data['rows'])
    with (dest / 'Image.csv').open('w', newline='') as f:
        image = dict(data['image'], ImageNumber='1')
        csv.writer(f).writerows([image.keys(), image.values()])


@pytest.mark.parametrize('name', sorted(REFS))
def test_numeric(tmp_path, name):
    tables(tmp_path, name)
    cmd = [sys.executable, str(ROOT/'tools/compare_exports.py'), '--case', name, str(tmp_path)]
    table = tmp_path/'Fibers.csv'
    rows = list(csv.reader(io.StringIO(table.read_text())))
    def write():
        with table.open('w', newline='') as f:
            csv.writer(f, lineterminator='\n').writerows(rows)
    rows[1:] = reversed(rows[1:])
    rows[1][0] = '1.0'
    write()
    assert subprocess.call(cmd) == 0
    rows[1][2] = '123.456789'
    write()
    assert subprocess.call(cmd) == 2
    rows[1][1] = rows[2][1]
    write()
    assert subprocess.call(cmd) == 1


@pytest.mark.skipif(not (shutil.which('bash') and shutil.which('shasum')), reason='Needs bash and shasum')
@pytest.mark.parametrize('key', ['cp','MacOS/cp','bad/cp','direct'])
def test_shell(tmp_path, key):
    # Substitute just the OS plist reader and default app location in a test copy.
    app = tmp_path/'Fake app.app'
    binary = app/'Contents/MacOS/cp'
    binary.parent.mkdir(parents=True)
    binary.write_text("""#!/bin/bash
set -eu
while [ "$#" -gt 0 ]; do
    case "$1" in
        -p) name="$(basename "$2" .cppipe)" ;;
        -i) case "$2" in */.*) exit 9 ;; esac ;;
        -o) dst="$2" ;;
    esac
    shift
done
cp "$FIXTURES/${name#Fiber}/"*.csv "$dst/"
""")
    binary.chmod(0o755)
    for fixture in ['tests/fixtures/2B_D9_ROI2.tif','demo/fiber_phantom.ome.tif']:
        (tmp_path/fixture).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/fixture, tmp_path/fixture)
    tools = tmp_path/'tools'
    tools.mkdir()
    shell = tools/'check_app.sh'
    src = (ROOT/'tools/check_app.sh').read_text().replace('/usr/libexec/PlistBuddy', 'read_plist_for_test')
    shell.write_text(src.replace('/Applications/CellProfiler.app', '$APP_TEST').replace(
        'set -euo pipefail', 'set -euo pipefail\nread_plist_for_test() { echo "$KEY_TEST"; }'))
    hidden = tmp_path/'.hidden'
    hidden.mkdir()
    valid = tmp_path/'visible tmp'
    valid.mkdir()
    for name in ('2D_demo','2D_ridge','3D_continuity'):
        tables(tmp_path/name, name)
    args = ['bash', str(shell)] + ([str(binary)] if key=='direct' else [])
    env = dict(os.environ, KEY_TEST=key, APP_TEST=str(app), TMPDIR=str(valid), FIXTURES=str(tmp_path))
    result = subprocess.run(args, cwd=hidden, env=env, capture_output=True, text=True)
    if key=='bad/cp':
        assert result.returncode==1 and 'Unexpected CFBundleExecutable' in result.stderr
    else:
        assert result.returncode==0, (result.stdout,result.stderr)
        assert result.stdout.count('matches the Linux reference')==3
        assert not list(hidden.glob('IdentifyFibers-check.*'))
