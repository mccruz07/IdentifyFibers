"""Build a release asset outside the public website. Standard library only."""
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION.txt').read_text('utf-8').splitlines()[0].split()[1]
NAME = 'IdentifyFibers-' + VERSION
FILE = NAME + '-Plugin.zip'
EXTRA = ['Start.html', 'CITATION.cff', 'VERSION.txt', 'PLUGIN_SHA256.json', 'NOTICE.txt', 'LICENSE',
         'LICENSE_FIRE.txt', 'verify_package.py', 'INSTALL.txt']


def payload(path):
    """The original RC1 shipped a collective citation. Preserve its exact bytes."""
    if VERSION == "2.0.0rc1" and path == ROOT / "CITATION.cff":
        return (ROOT / "tools/rc1/CITATION.cff").read_bytes()
    return path.read_bytes()


def archive(paths, root=ROOT, prefix=''):
    """Use fixed dates and portable file modes. Never include cache or hidden files."""
    content = io.BytesIO()
    with zipfile.ZipFile(content, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(paths):
            if path.is_symlink():
                raise ValueError(path)
            name = path.relative_to(root).as_posix()
            info = zipfile.ZipInfo(prefix + name, (2026, 12, 29, 12, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zf.writestr(info, payload(path), zipfile.ZIP_DEFLATED, compresslevel=9)
    return content.getvalue()


def installer_files():
    quick = ROOT / "examples" / "QuickStart"
    paths = list((ROOT/'active_plugins').rglob('*.py')) + [ROOT/q for q in EXTRA]
    paths.extend(p for p in quick.rglob("*") if p.is_file()
                 and p.suffix in (".tif", ".cppipe", ".md"))
    return paths


def main():
    paths = installer_files()
    import hashlib
    destination = ROOT / 'dist' / VERSION
    destination.mkdir(parents=True, exist_ok=True)
    data = archive(paths, prefix=NAME+'-Plugin/')
    digest = hashlib.sha256(data).hexdigest()
    expected = dict(line.split()[::-1] for line in (ROOT/'SHA256SUMS.txt').read_text('ascii').splitlines())
    if expected.get(FILE) != digest:
        raise ValueError("Archive differs from the release. Check source and zlib version before publishing.")
    for filename, content in ((FILE, data), ('SHA256SUMS.txt', (digest+'  '+FILE+'\n').encode('ascii'))):
        out = destination / filename
        if out.exists() and out.read_bytes() != content:
            raise FileExistsError(out)
        out.write_bytes(content)
    print(destination / FILE)


if __name__ == '__main__':
    main()
