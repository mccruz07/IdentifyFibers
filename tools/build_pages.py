"""Rebuild static pages with markdown-it-py 4.0.0 or later. Run from the repository root."""
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from release_archives import ROOT, VERSION

GH = "https://github.com/mccruz07/IdentifyFibers"

DOC = ROOT/'docs'
LABELS = json.loads((ROOT/'tools/site_labels.json').read_text('utf-8'))
MD = MarkdownIt('commonmark', {'html':False}).enable('table')
ESC = html.escape
PAGES = {}
HEAD = {}
AUX = {}
OFFICE = dict(en='english',es='español',**{'pt-BR':'português'})


def name(lang, n=0):
    if n:
        return lang + '-' + str(n) + '.html'
    return 'index' + ('.'+lang if lang!='en' else '') + '.html'


def slug(s):
    return re.sub(r'[^\w\- ]', '', s.lower()).replace(' ', '-')


def write(filename, txt):
    path = DOC/filename
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes((txt.rstrip()+'\n').encode('utf-8'))


def markup(text, src, lang, part):
    def resolve(m):
        kind, url = m.groups()
        url = html.unescape(url)
        if url.startswith(('https://','http://','mailto:')):
            return m.group()
        rel, _, section = unquote(url).partition('#')
        file = (src.parent/rel).resolve() if rel else src
        key = file.relative_to(ROOT).as_posix()
        extra = ''
        if file.name.startswith('manual.') and file.parent==DOC:
            other = file.name.split('.')[1]
            dest = name(other, HEAD[other].get(section, 0))
            if section and section not in HEAD[other]:
                raise ValueError((key,section,other))
        elif file.parent==ROOT and file.name.startswith('README'):
            dest = name(lang)
        elif file.parent==DOC and file.name.startswith('privacy.'):
            dest = file.name.split('.')[1].split('-')[0]+'/privacy/index.html'
        elif file.suffix=='.md':
            dest = 'read-'+key[:-3].replace('/','-')+'.html'
            AUX[key] = dest
        elif file.parent==DOC/'assets':
            dest = 'assets/'+file.name
        elif file.is_dir():
            dest = GH+'/tree/main/'+key
        elif file.is_file() and file.suffix not in ('.png','.svg','.html','.txt','.cff'):
            dest = GH+'/blob/main/'+key
        else:
            if not file.is_file():
                raise FileNotFoundError(key)
            dest = 'files/'+key
            (DOC/dest).parent.mkdir(parents=True,exist_ok=True)
            if key == 'examples/Checks/Inspect.html':
                write(dest,file.read_text('utf-8').replace('href="README.md"', 'href="../../../read-examples-Checks-README.html"'))
            else:
                shutil.copyfile(file,DOC/dest)
            if file.suffix not in ('.png','.svg','.html','.txt'):
                extra=' download'
        return kind+'="'+ESC(dest+('#'+section if section else ''))+'"'+extra
    tokens=MD.parse(text)
    for k, tok in enumerate(tokens):
        if tok.type=='heading_open':
            tok.attrSet('id',slug(tokens[k+1].content))
            if part:
                tok.tag='h1' if tok.tag=='h2' else 'h2'
                tokens[k+2].tag=tok.tag
    result=MD.renderer.render(tokens,MD.options,{})
    result=re.sub(r'(href|src)="([^"]*)"',resolve,result)
    return result.replace('<table>', '<div class="scroll" tabindex="0"><table>').replace('</table>','</table></div>')


def nav(lang, current):
    return ''.join('<a href="'+name(lang,n)+'"'+(' aria-current="page"' if current==n else '')+'>'+ESC(title)+'</a>' for n,(title,_) in PAGES[lang].items())


def chrome(lang, n, title, body, aux=False):
    from field_guide import PRIVACY_META
    l=LABELS[lang]
    menu=''.join('<a hreflang="'+k+'" lang="'+k+'" title="'+d['language']+'" href="'+name(k,n)+'"'+(' aria-current="page"' if k==lang and not aux else '')+'>'+d['short']+'</a>' for k,d in LABELS.items())
    valid='read-VALIDATION.html#'+OFFICE[lang]
    extra_script = '<script src="survey.js" defer></script>' if n==6 and not aux else ''
    return f'''<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
{PRIVACY_META}
<title>{ESC(title)} · IdentifyFibers {VERSION}</title>
<meta name="description" content="{ESC(l['intro'])}">
<link rel="stylesheet" href="guide.css"><script src="search-{lang}.js" defer></script><script src="guide.js" defer></script>{extra_script}</head>
<body><header><div><a class="logo" href="{name(lang)}"><svg aria-hidden="true" viewBox="0 0 36 31" stroke-linecap="round" stroke-width="3.3" fill="none"><path stroke="#69dac1" d="M2 24Q13 24 18 14T34 4"/><path stroke="#f1bd75" d="M2 5Q12 5 17 17T34 27"/><path stroke="#abe8fd" d="M3 30Q17 27 22 17T34 10"/></svg>IdentifyFibers <b>v{VERSION}</b></a>
<div class="lookup"><input autocomplete="off" aria-label="{l['search']}" id="lookup" placeholder="{l['search']}" type="search" aria-controls="hits"><div id="hits" data-empty="{ESC(l['empty'])}" aria-live="polite" hidden></div></div>
<nav>{menu}</nav></div></header>
<main>{body}</main>
<footer><div><span>IdentifyFibers {VERSION} · CellProfiler 4.2.8</span>
<a href="{name(lang)}">{l['overview']}</a><a href="{valid}">{l['release']}</a>
Mário Costa Cruz · <a href="{lang[:2]}/privacy/index.html">{l['privacy']}</a>
<a href="files/CITATION.cff" download>CITATION.cff</a><a href="files/NOTICE.txt">{l['attribution']}</a>
<a href="files/LICENSE.txt">BSD-3-Clause</a><a href="files/LICENSE_FIRE.txt">FIRE</a></div></footer></body></html>'''


def home(lang):
    t=LABELS[lang]
    cards=''.join(f'<a href="{name(lang,n)}"><small>{label} <span>↗</span></small>{ESC(t["features"][k])}</a>' for k,(n,label) in enumerate([(2,'2D'),(3,'3D'),(6,'CSV')]))
    cards=cards.replace('href="'+name(lang,6)+'"', 'href="'+name(lang,6)+'#survey"')
    chapters=''.join(f'<a href="{name(lang,n)}"><b>{n:02}</b>{ESC(h.partition(". ")[2])}</a>' for n,(h,_) in PAGES[lang].items())
    content=f'''<div class="hero"><div><div class="kicker">{t['home']} · CellProfiler 4.2.8</div>
<h1>{t['title']}</h1><p>{t['intro']}</p>
<div class="actions"><a class="button primary" href="{GH}/releases">{t['download']} ↗</a>
<a class="button" href="{name(lang,1)}">{t['start']} →</a></div>
<p class="dim">{t['note']}</p></div>
<figure><a href="assets/representative.png" title="{t['original']}"><img src="assets/representative.png" alt="{t['caption']}"></a><figcaption>{t['caption']}</figcaption></figure></div>
<h2>{t['choose']}</h2><div class="grid">{cards}</div>
<h2>{t['guide']}</h2><div class="index">{chapters}</div>
<div class="box"><p>{t['review']}</p><a href="files/examples/Tracks/Compare/Inspect.html">{t['example']} ↗</a></div>
<p class="dim">{t['platform']} {t['issue']}</p>'''
    return chrome(lang,0,t['home'],content)


def spacing(t):
    inputs=''.join(f'<label>{axis} (µm)<input name="{axis}" inputmode="decimal" value="{num}" autocomplete="off" required></label>' for axis,num in zip('XYZ',('0.25','0.25','0.80')))
    return f'''<form class="box" id="spacing"><h3>{t['tools']}</h3><p>{t['explain']}</p>
<div>{inputs}</div><p class="dim">{t['relative']}</p><output aria-live="polite" data-error="{t['error']}" data-unequal="{ESC(t['unequal'])}"></output></form>'''


def batch(t):
    words=t['reader']
    sample=(DOC/'assets'/'irm-survey.csv').read_text(encoding="utf8")
    return f'''<section class="survey" id="survey" aria-labelledby="survey-title">
<h2 id="survey-title">{words["heading"]}</h2><p>{words["lead"]}</p>
<div class="controls"><label class="button primary">{words["load"]}<input type="file" accept=".csv,.tsv,.txt" id="local"></label>
<button class="button" id="demo" type="button">{words["example"]}</button>
<a download href="assets/irm-survey.csv">{words["download"]} ↓</a></div>
<p id="origin" class="dim"></p>
<details id="series" hidden><summary>{words["series"]}</summary><select aria-label="{words["series"]}"></select></details>
<div aria-live="polite" id="survey-output"></div>
<template id="example-data">{ESC(sample)}</template>
<template id="survey-language">{ESC(json.dumps(words,ensure_ascii=False))}</template></section>'''


def chapter(lang,n):
    t=LABELS[lang]
    title,raw=PAGES[lang][n]
    body=markup(raw, DOC/('manual.'+lang+'.md'), lang,n)
    if n==3:
        body=body.replace('</h1>', '</h1>'+spacing(t),1)
    if n==6:
        body=body.replace('</h1>', '</h1>'+batch(t),1)
    links=nav(lang,n)
    index = '<a href="'+name(lang)+'">'+t['overview']+'</a>'
    def step(target, caption):
        target=target%9
        label=PAGES[lang][target][0] if target else t['overview']
        return f'<a href="{name(lang,target)}"><small>{caption}</small>{ESC(label)}</a>'
    markup_page=f'''<div class="layout"><details class="mobile"><summary>{t['contents']}</summary>{index}{links}</details>
<aside><small>{t['guide']}</small>{index}{links}<hr><a class="button primary" href="{GH}/releases">{t['download']} ↗</a></aside>
<article><small>{t['guide']} / {n:02} · 08</small>{body}
<nav class="pager">{step(n-1,'← '+t['back'])}{step(n+1,t['next']+' →')}</nav></article></div>'''
    return chrome(lang,n,title,markup_page)


def build():
    from pocket import create
    create(LABELS, MD, batch, spacing)
    (DOC/'.nojekyll').touch()
    (DOC/'files').mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'LICENSE',DOC/'files/LICENSE.txt')
    for lang in LABELS:
        text=(DOC/('manual.'+lang+'.md')).read_text('utf-8')
        pages=PAGES[lang]={}
        heads=HEAD[lang]={}
        index=[]
        for n,s in enumerate(re.split(r'(?m)^## ',text)[1:],1):
            title=s.splitlines()[0]
            pages[n]=title,'## '+s
            for i,section in enumerate(re.split(r'(?m)^### ',s)):
                h=section.splitlines()[0]
                key=slug(h)
                heads[key]=n
                index.append([h,name(lang,n)+'#'+key,section[len(h):].strip()])
        if len(pages)!=8: raise ValueError(lang)
        write('search-'+lang+'.js','window.guideSearch='+json.dumps(index,ensure_ascii=False)+';')
    for lang in LABELS:
        write(name(lang), home(lang))
        for n in PAGES[lang]:
            write(name(lang,n),chapter(lang,n))
    AUX["verification/README.md"] = "read-verification-README.html"
    done=set()
    while set(AUX)-done:
        key=sorted(set(AUX)-done)[0]
        done.add(key)
        p=ROOT/key
        tx=p.read_text('utf-8')
        title=tx.splitlines()[0].lstrip('# ')
        body=markup(tx,p,'en',0)
        add='<a href="index.pt-BR.html">Português</a><a href="index.html">English</a><a href="index.es.html">Español</a>'
        page='<div class="layout"><aside><small>IdentifyFibers</small>'+add+'<hr>'+nav('en',0)+'</aside><article>'+body+'</article></div>'
        write(AUX[key],chrome('en',0,title,page,True))

    from field_guide import build as build_guide
    build_guide(markup, spacing, batch)


if __name__=='__main__':
    build()
