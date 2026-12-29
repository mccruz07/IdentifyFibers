"""Run integrity, provenance and site checks on the full release with Python 3.8+."""
import ast
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit
import zipfile

from release_archives import FILE, ROOT, NAME, VERSION, EXTRA
sys.path.insert(0, str(ROOT))
from verify_package import verify

DOC = ROOT / 'docs'
V = ROOT / 'verification'
PLUGIN = ROOT / 'active_plugins'
APPROVED = set(('__future__ collections colorsys contextlib contextvars dataclasses functools '
                'hashlib heapq itertools math operator threading typing weakref '
                'identifyfibers_engine cellprofiler_core numpy scipy skimage matplotlib').split())


def require(test, text):
    if not test:
        raise ValueError(text)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


class Links(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids, self.targets = set(), []
        self.feed(path.read_text('utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if 'id' in fields:
            self.ids.add(fields['id'])
        for k in ('href','src'):
            if fields.get(k):
                self.targets.append(fields[k])


def check_pages():
    pages = {p: Links(p) for p in DOC.glob('*.html')}
    for lang in ('en', 'es', 'pt-BR'):
        require(all(DOC/(lang+'-'+str(i)+'.html') in pages for i in range(1, 9)), lang)
    n = 0
    for p, page in pages.items():
        for url in page.targets:
            u = urlsplit(url)
            if u.scheme or u.netloc:
                continue
            f = (p.parent / unquote(u.path)).resolve() if u.path else p
            msg = p.name+' -> '+url
            require(DOC in f.parents and f.is_file(), msg)
            if u.fragment:
                require(f in pages and unquote(u.fragment) in pages[f].ids, msg)
            n += 1
    print('Local documentation links checked:', n)


def main():
    require(VERSION == '1.0.1' and verify(PLUGIN) == 47, 'Unexpected package')
    old = read(V/'rc12.json')
    new = read(ROOT/'PLUGIN_SHA256.json')
    require(set(old) == set(new), 'Module list differs')
    stamps = {
        'identifyfibers_engine/__init__.py': (b'__version__ = "1.0.1"', b'__version__ = "1.0.1rc12"'),
        'identifyfibers_engine/cellprofiler_module.py': (b'IdentifyFibers 1.0.1', b'IdentifyFibers 1.0.1rc11')
    }
    require({k for k in old if old[k] != new[k]} == set(stamps), 'Unexpected code changes')
    for path, (current, original) in stamps.items():
        data = (PLUGIN/path).read_bytes()
        require(data.count(current)==1 and sha(data.replace(current,original,1))==old[path],
                'Unexpected change beyond version: '+path)
    imports = set()
    for rel in new:
        for node in ast.walk(ast.parse((PLUGIN/rel).read_bytes())):
            if isinstance(node, ast.Import):
                imports.update(a.name.split('.')[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                imports.add(node.module.split('.')[0])
    require(imports == APPROVED, 'Import set changed: '+str(imports ^ APPROVED))
    expected = {x: ROOT/x for x in EXTRA}
    expected.update({'active_plugins/'+x:PLUGIN/x for x in new})
    with zipfile.ZipFile(DOC/'downloads'/FILE) as z:
        prefix = NAME+'-Plugin/'
        require(sorted(z.namelist())==sorted(prefix+k for k in expected),'Installer contents')
        for name, file in expected.items():
            require(z.read(prefix+name)==file.read_bytes(),'Installer mismatch: '+name)
    print('Plugin, installer, imports and RC12 code equivalence verified.')
    records = [read(V/('native'+i+'.json')) for i in ('38','39')]
    for r in records:
        require(r['system']=='Linux' and r['complete'] and len(r['cases'])==23 and not r['different_demo_tables'],'Native case results')
        require(r['version']=='IdentifyFibers '+VERSION and r['plugin_manifest_sha256']==sha((ROOT/'PLUGIN_SHA256.json').read_bytes()),'Wrong build tested')
    for key in ('cases','workflows'):
        require(records[0][key]==records[1][key], 'Differing '+key)
    require(read(V/'irm.json')['values']==5289,'IRM export')
    suites = read(V/'tests.json')
    for name, (passed, skipped) in {'38':(1544,0), '39':(1544,0), 'np':(1420,65), 'np2':(1420,65)}.items():
        require(suites[name] == dict(passed=passed, skipped=skipped, errors=0, failures=0,
                                      tests=passed+skipped), 'Test results '+name)
    print('Recorded Linux runs agree on 23 workflows.')
    check_pages()


if __name__ == '__main__':
    main()
