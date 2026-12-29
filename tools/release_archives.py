"""Build the offline installer and small, linked example bundles. Standard library only."""
import io
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION.txt').read_text('utf-8').splitlines()[0].split()[1]
NAME = 'IdentifyFibers-' + VERSION
FILE = NAME + '-Plugin.zip'
EXTRA = ['Start.html', 'CITATION.cff', 'VERSION.txt', 'PLUGIN_SHA256.json', 'NOTICE.txt', 'LICENSE',
         'LICENSE_FIRE.txt', 'verify_package.py', 'INSTALL.txt']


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
            zf.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED, compresslevel=9)
    return content.getvalue()


def installer_files():
    quick = ROOT / "examples" / "QuickStart"
    paths = list((ROOT/'active_plugins').rglob('*.py')) + [ROOT/q for q in EXTRA]
    paths.extend(p for p in quick.rglob("*") if p.is_file()
                 and p.suffix in (".tif", ".cppipe", ".md"))
    return paths


def main():
    paths = installer_files()
    destination = ROOT/'docs'/'downloads'
    destination.mkdir(exist_ok=True)
    (destination/FILE).write_bytes(archive(paths, prefix=NAME+'-Plugin/'))


if __name__ == '__main__':
    main()
