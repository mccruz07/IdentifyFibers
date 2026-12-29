"""Run integrity, provenance and site checks on the full release with Python 3.8+."""
import ast
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit
import io
import zipfile

from release_archives import FILE, ROOT, NAME, VERSION, installer_files, archive, payload
sys.path.insert(0, str(ROOT))
from verify_package import verify

DOC = ROOT / 'docs'
V = ROOT / 'verification'
PLUGIN = ROOT / 'active_plugins'
APPROVED = set(('__future__ collections colorsys contextlib contextvars dataclasses functools '
                'hashlib heapq itertools math operator textwrap threading typing weakref '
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
    pages = {p: Links(p) for p in DOC.rglob('*.html')}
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
    check_guide(pages)


def check_guide(pages):
    """Catch missing public routes and stale search indexes in generated archives."""
    import base64
    import math
    import re
    from portable_guide import files

    def js(name):
        data = (DOC/'if-docs'/name).read_text('utf-8')
        return json.loads(data.partition('=')[2].strip().rstrip(';'))

    guide = js('content.js')
    keys = guide['slugs']
    required = 'home start preanalysis 2d compare 3d masks troubleshoot metrics orientation methods cite privacy'.split()
    require(keys == required, 'Public chapter missing or renamed')
    require((DOC/'.nojekyll').is_file() and (DOC/'wiki/Home.md').is_file(), 'Missing Pages or Markdown entry')
    for p in DOC.rglob('*'):
        if p.is_file():
            require(not zipfile.is_zipfile(p), 'Unexpected archive under docs: '+str(p))
    for p, page in pages.items():
        for url in page.targets:
            require('downloads/' not in url and not urlsplit(url).path.lower().endswith('.zip'),
                    'Direct distribution link on '+str(p))
    old = dict(start=1, **{'2d':2,'3d':2}, troubleshoot=1, metrics=1, methods=3, cite=1)
    portable = files()
    portable_keys = set(portable['assets']) | set(portable['redirects'])
    for p, page in pages.items():
        rel = p.relative_to(DOC).as_posix()
        require(rel in portable_keys, 'Portable page missing: '+rel)
        if rel in portable['redirects']:
            default, mapping = portable['redirects'][rel]
            require(DOC/default/'index.html' in pages, rel)
            for anchor, route in mapping.items():
                require(anchor in pages[DOC/route/'index.html'].ids, rel+'#'+anchor)
            continue
        for link in page.targets:
            u = urlsplit(link)
            if u.scheme or u.netloc or not u.path:
                continue
            target = (p.parent / unquote(u.path)).resolve().relative_to(DOC).as_posix()
            require(target in portable_keys, 'Portable link missing: '+target)
    for lang in ('pt', 'en', 'es'):
        route = {k:DOC/lang/('' if k=='home' else k)/'index.html' for k in keys}
        for key, page in route.items():
            require(page in pages and (DOC/'wiki'/(lang+'-'+key+'.md')).is_file(), lang+'/'+key)
            markup = page.read_text('utf-8')
            require('data-language="'+lang+'" data-topic="'+key+'"' in markup and
                    VERSION in markup and 'guide.invalid' not in markup, str(page))
            ids = re.findall(r'\bid="([^"]+)"',markup)
            require(len(ids)==len(set(ids)), 'Duplicate id in '+str(page))
            controls = dict(metrics=['survey','column-filter','demo'], compare=['viewer','annotated'],
                            home=['viewer'], **{'3d':['spacing']})
            anchors = ['topic'+str(i) for i in range(old.get(key,0))]
            require(set(['side','search','lang','main']+controls.get(key,[])+anchors) <= set(ids), str(page))
        results = js('search-'+lang+'.js')
        require({s[0] for s in results}==set(keys), 'Search index incomplete for '+lang)
        for k, ref, title, _ in results:
            require(title and (not ref or ref in pages[route[k]].ids), lang+'/'+k+'#'+ref)
    field = js('traces.js')
    require(sha((DOC/'if-docs/traces.js').read_bytes()) ==
            'b99a86fb53a974c872e4a2526e2a8e8779cca6e53f62badd022d12e0866ecde5', 'Viewer data changed')
    require(len(base64.b64decode(field['pixels'],validate=True))==field['w']*field['h'],'Viewer raster')
    demo = read(ROOT/'demo/linux_exports.json')
    names = dict(zip(['Otsu','Directional hysteresis','Ridge hysteresis'],
                     ['2D_demo','2D_hysteresis','2D_ridge']))
    require([r['method'] for r in field['runs']]==list(names), 'Viewer method selection')
    total=0
    for run in field['runs']:
        key = names[run['method']]
        ref = demo[key]
        report = ref['image']
        require(len(run['paths'])==len(ref['rows'])==int(report['Count_Fibers']),key)
        require(run['coverage']==float(report['FiberQC_CoveragePercent']) and
                run['length']==float(report['FiberSummary_MeanCenterlineLength']),key)
        col=ref['columns'].index('Fiber_CenterlineLength')
        for line, row in zip(run['paths'],ref['rows']):
            require(all(0<=x<field['w'] and 0<=y<field['h'] for y,x in line),key)
            length=sum(math.dist(a,b) for a,b in zip(line,line[1:]))
            require(math.isclose(length,float(row[col]),rel_tol=1e-12),key+' path '+row[1])
            total+=1
    print('Interactive guide:', len(keys)*3, 'pages, 24 legacy redirects and',total,'demo trajectories verified.')


def main():
    require(VERSION == '2.0.0rc1' and verify(PLUGIN) == 54, 'Unexpected package')
    new = read(ROOT/'PLUGIN_SHA256.json')
    digest = sha((ROOT/'PLUGIN_SHA256.json').read_bytes())
    require('version: "'+VERSION+'"' in (ROOT/'CITATION.cff').read_text(encoding='utf-8'), 'Software citation')
    imports = set()
    for rel in new:
        for node in ast.walk(ast.parse((PLUGIN/rel).read_bytes())):
            if isinstance(node, ast.Import):
                imports.update(a.name.split('.')[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                imports.add(node.module.split('.')[0])
    require(imports == APPROVED, 'Import set changed: '+str(imports ^ APPROVED))
    expected = {file.relative_to(ROOT).as_posix():file for file in installer_files()}
    require(len([f for f in expected if f.endswith('.cppipe')])==8, 'Missing practice examples')
    require('Start.html' in expected, 'Missing quick guide')
    sums = (ROOT/'SHA256SUMS.txt').read_text('ascii').splitlines()
    pinned = dict(line.split()[::-1] for line in sums)
    require(len(sums)==2 and pinned == {
        'IdentifyFibers-1.0.1-Plugin.zip':'869174b5c966bdafb499049f7273ae3e294b42d492890eceb3fe97108a986bcd',
        'IdentifyFibers-2.0.0rc1-Plugin.zip':'4ef60b824b621e9da5a90d7440de8fa4c7adb31a56de279a1305de6289a30002'
    }, 'Release checksums changed')
    for lang in ('en', 'pt', 'es'):
        start=(DOC/lang/'start/index.html').read_text('utf-8')
        require(all(k in start and v in start for k,v in pinned.items()), 'Incomplete checksum guide '+lang)
        require('https://github.com/mccruz07/IdentifyFibers/releases' in start, 'Release URL '+lang)
    data = archive(installer_files(), prefix=NAME+'-Plugin/')
    if len(sys.argv) > 1:
        if len(sys.argv)!=2:
            raise SystemExit("Supply the optional path to the directory with both releases.")
        for name, asset_digest in pinned.items():
            directory=Path(sys.argv[1])/name.split('-')[1]
            raw=(directory/name).read_bytes()
            require(sha(raw)==asset_digest, name)
            require((directory/'SHA256SUMS.txt').read_text('ascii').splitlines()==[asset_digest+'  '+name],name)
            with zipfile.ZipFile(io.BytesIO(raw)) as package:
                require(package.testzip() is None, name)
            if name == FILE:
                data=raw
        print("Both original release assets and their checksum files verified.")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        prefix = NAME+'-Plugin/'
        require(sorted(z.namelist())==sorted(prefix+k for k in expected),'Installer contents')
        for name, file in expected.items():
            require(z.read(prefix+name)==payload(file),'Installer mismatch: '+name)
    print('54 plugin files, allowed imports and installer contents agree.')
    matrix=read(V/'matrix.json')
    pipes = {p.relative_to(ROOT).as_posix():sha(p.read_bytes())
             for folder in ('demo','examples') for p in (ROOT/folder).rglob('*.cppipe')}
    require(matrix==pipes and len(pipes)==31, 'Workflow files differ')
    prior = read(V/'baseline101.json')
    require(prior['version']=='IdentifyFibers 1.0.1', 'Missing reference')
    records = [read(V/('native'+i+'.json')) for i in ('38','39')]
    for r in records:
        require(r['system']=='Linux' and r['complete'] and len(r['cases'])==23 and not r['different_demo_tables'],'Native case results')
        require(r['version']=='IdentifyFibers '+VERSION and r['plugin_manifest_sha256']==digest,'Wrong build tested')
        for key in ('cases','workflows'):
            require(r[key]==prior[key], 'Fixed-width regression in '+key)
        for dim, count in (('2D',3), ('3D',2)):
            study=r['preanalysis'][dim]
            require(study['same_fixed_objects'] and study['preview_agrees'] and study['field_count']==count,dim)
            unit="px" if dim=='2D' else "um"
            require(study['automatic']['Source']==1 and study['reference']['Source']==2,dim+' source')
            require(study['automatic']['MaxWidth_'+unit]>study['reference']['MaxWidth_'+unit],dim+' standard')
    require(records[0]['preanalysis']==records[1]['preanalysis'],'Differing surveys')
    a,b=[read(V/('irm'+i+'.json')) for i in ('38','39')]
    require(a['plugin_sha256']==b['plugin_sha256']==digest,'IRM manifest')
    require(len(a['cases'])==len(b['cases'])==6,'IRM cases')
    for case, row in a['cases'].items():
        other=b['cases'][case]
        require(row['engine_replayed'] and row['checks_per_object']==3,'Empty object checks')
        ref=case.endswith('_reference')
        require(row['fields']==(65 if ref else 66) and row['setup_columns']==15,'Fields or columns')
        require(row['fallback_fields']==(0 if ref else 5),'Unexpected fallback status')
        for key in ('fields','setup_columns','objects','fallback_fields','skeleton_sha256','fibers_sha256'):
            require(row[key]==other[key], 'Different IRM export '+case+' '+key)
    require(sum(r['objects'] for r in a['cases'].values())==19268,'Object total')
    suites=read(V/'tests.json')
    for name, (passed, skipped) in {'38':(1786,0), '39':(1786,0), 'np':(1578,67), 'np2':(1578,67)}.items():
        require(suites[name] == dict(passed=passed,skipped=skipped,errors=0,failures=0,
                                     tests=passed+skipped), 'Test results '+name)
    print('Recorded Linux runs agree on 31 workflows and 393 IRM cycles per environment.')
    pilot = read(V/'pilot.json')
    require(sha((DOC/'assets/Compare.html').read_bytes())==pilot['viewer_sha256'], 'IRM viewer')
    require(pilot['plugin_manifest_sha256']==digest, 'IRM settings')
    require(pilot['runs']==['fixed38','fixed39','reference38','reference39'], 'Pilot reports')
    require(len(pilot['IRM'])==9 and all(r['targets']==63 for r in pilot['IRM'].values()), 'Pilot fields')
    require(sum(r['objects'] for r in pilot['IRM'].values())==27578,'Pilot objects')
    for t in ('23','37'):
        gel=pilot['gels']
        require(gel['Reference'+t]['fibers_sha256']==gel['Lock'+t]['fibers_sha256'], 'Gel lock')
        require(gel['Preview'][t]['Profiles']==gel['Run'][t]['Profiles'], 'Gel survey')
    check_pages()


if __name__ == '__main__':
    main()
