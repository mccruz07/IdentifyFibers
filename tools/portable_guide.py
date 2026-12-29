"""Export a single local guide from the generated static site. No third-party imports."""
import argparse
from base64 import b64encode
from html import unescape
import json
from pathlib import Path
import re
from release_archives import ROOT, NAME, VERSION


def files():
    base = ROOT / "docs"
    redirects = {}
    assets = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(base).as_posix()
        if p.suffix.lower() in {'.zip', '.py', '.cppipe', '.tif', '.npz', '.exe', '.pkg', '.dmg'}:
            raise ValueError('Unexpected package or data file in Pages: '+rel)
        if p.parent == base / "if-docs" and p.suffix not in (".js", ".css", ".svg"):
            continue
        if p.parent == base / "if-docs" and p.name == "legacy.js":
            continue
        if p.parent == base and p.suffix not in (".js", ".css", ".html"):
            continue
        if rel.startswith("wiki/") or rel == "assets/overview.png":
            continue
        if p.parent == base and re.fullmatch(r'(en|pt-BR|es)-[1-8]\.html', rel):
            route, anchors = re.search(r'data-route="([^"]+)" data-anchors="([^"]*)"', p.read_text("utf-8")).groups()
            redirects[rel] = [route, json.loads(unescape(anchors))]
            continue
        assets[rel] = b64encode(p.read_bytes()).decode("ascii")
    return dict(assets=assets, redirects=redirects)


def build(target):
    html = (ROOT / "tools" / "portable_shell.html").read_text("utf-8")
    body = json.dumps(files(), ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    target.write_bytes(html.replace("@@VERSION@@", VERSION).replace("@@PAYLOAD@@", body).encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, nargs="?", default=ROOT.parent / (NAME+"-Manual.html"))
    build(parser.parse_args().target)
